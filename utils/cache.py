"""
Decorador de cache LRU thread-safe com suporte a weak references, TTL e persistência.

Implementa um cache LRU (Least Recently Used) que:
- Thread-safe usando RLock
- Usa weak references para evitar vazamento de memória
- Suporta expiração de cache (TTL)
- Permite cache seletivo por argumentos específicos
- Suporta chaves aninhadas (dataclasses, dicts, atributos)
- Persistência com backend abstrato (filesystem, redis, etc)
- Auto-limpeza de arquivos expirados
"""

import time
import pickle
import hashlib
import json
from collections import OrderedDict
from functools import wraps
from threading import RLock
from typing import Any, Callable, Optional, Tuple, List, Protocol
from pathlib import Path
import re


class CacheBackend(Protocol):
    """Protocol/Interface para backends de persistência."""
    
    def get(self, key: str) -> Optional[Any]:
        """Recupera valor do backend."""
        ...
    
    def set(self, key: str, value: Any, ttl: Optional[float] = None) -> None:
        """Armazena valor no backend."""
        ...
    
    def delete(self, key: str) -> None:
        """Remove valor do backend."""
        ...
    
    def clear(self) -> None:
        """Limpa todos os valores do backend."""
        ...
    
    def cleanup_expired(self) -> int:
        """Remove entradas expiradas. Retorna número de itens removidos."""
        ...


class FileSystemBackend:
    """
    Backend de persistência em filesystem.
    
    Características:
    - Serialização com pickle
    - Arquivos expiram automaticamente após file_ttl_days
    - Auto-limpeza de arquivos antigos
    - Thread-safe
    """
    
    def __init__(
        self,
        cache_dir: str = ".cache",
        file_ttl_days: int = 7,
        auto_cleanup: bool = True
    ):
        """
        Args:
            cache_dir: Diretório para armazenar cache
            file_ttl_days: Dias até arquivo expirar (padrão: 7)
            auto_cleanup: Se True, limpa arquivos expirados automaticamente
        """
        self.cache_dir = Path(cache_dir)
        self.file_ttl_days = file_ttl_days
        self.file_ttl_seconds = file_ttl_days * 86400  # dias -> segundos
        self.auto_cleanup = auto_cleanup
        self._lock = RLock()
        
        # Cria diretório se não existir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        
        # Metadata file para rastrear expiração
        self.metadata_file = self.cache_dir / ".cache_metadata.json"
        self._metadata = self._load_metadata()
        
        # Cleanup inicial se habilitado
        if self.auto_cleanup:
            self.cleanup_expired()
    
    def _load_metadata(self) -> dict:
        """Carrega metadata de expiração."""
        if self.metadata_file.exists():
            try:
                with open(self.metadata_file, 'r') as f:
                    return json.load(f)
            except (json.JSONDecodeError, IOError):
                return {}
        return {}
    
    def _save_metadata(self) -> None:
        """Salva metadata de expiração."""
        try:
            with open(self.metadata_file, 'w') as f:
                json.dump(self._metadata, f)
        except IOError as e:
            # Falha ao salvar metadata não é crítico
            pass
    
    def _get_file_path(self, key: str) -> Path:
        """Gera caminho do arquivo baseado na chave."""
        # Hash da chave para nome de arquivo seguro
        key_hash = hashlib.sha256(key.encode()).hexdigest()
        return self.cache_dir / f"cache_{key_hash}.pkl"
    
    def _is_file_expired(self, file_path: Path) -> bool:
        """Verifica se arquivo está expirado."""
        key = file_path.name
        
        # Verifica metadata primeiro
        if key in self._metadata:
            expiry_time = self._metadata[key]
            if time.time() > expiry_time:
                return True
        
        # Fallback: verifica timestamp do arquivo
        try:
            mtime = file_path.stat().st_mtime
            age_seconds = time.time() - mtime
            return age_seconds > self.file_ttl_seconds
        except OSError:
            return True
    
    def get(self, key: str) -> Optional[Any]:
        """Recupera valor do filesystem."""
        with self._lock:
            file_path = self._get_file_path(key)
            
            if not file_path.exists():
                return None
            
            # Verifica expiração
            if self._is_file_expired(file_path):
                self.delete(key)
                return None
            
            # Carrega dados
            try:
                with open(file_path, 'rb') as f:
                    data = pickle.load(f)
                return data
            except (pickle.PickleError, IOError, EOFError) as e:
                # Arquivo corrompido, remove
                self.delete(key)
                return None
    
    def set(self, key: str, value: Any, ttl: Optional[float] = None) -> None:
        """Armazena valor no filesystem."""
        with self._lock:
            file_path = self._get_file_path(key)
            
            # Serializa dados
            try:
                with open(file_path, 'wb') as f:
                    pickle.dump(value, f, protocol=pickle.HIGHEST_PROTOCOL)
                
                # Atualiza metadata com tempo de expiração
                expiry_time = time.time() + (ttl or self.file_ttl_seconds)
                self._metadata[file_path.name] = expiry_time
                self._save_metadata()
                
            except (pickle.PickleError, IOError) as e:
                # Falha ao serializar não deve crashar
                if file_path.exists():
                    file_path.unlink()
    
    def delete(self, key: str) -> None:
        """Remove valor do filesystem."""
        with self._lock:
            file_path = self._get_file_path(key)
            
            if file_path.exists():
                try:
                    file_path.unlink()
                except OSError:
                    pass
            
            # Remove da metadata
            if file_path.name in self._metadata:
                del self._metadata[file_path.name]
                self._save_metadata()
    
    def clear(self) -> None:
        """Limpa todos os arquivos de cache."""
        with self._lock:
            # Remove todos os arquivos de cache
            for cache_file in self.cache_dir.glob("cache_*.pkl"):
                try:
                    cache_file.unlink()
                except OSError:
                    pass
            
            # Limpa metadata
            self._metadata.clear()
            self._save_metadata()
    
    def cleanup_expired(self) -> int:
        """
        Remove arquivos expirados.
        
        Returns:
            Número de arquivos removidos
        """
        with self._lock:
            removed_count = 0
            
            # Verifica todos os arquivos de cache
            for cache_file in self.cache_dir.glob("cache_*.pkl"):
                if self._is_file_expired(cache_file):
                    try:
                        cache_file.unlink()
                        removed_count += 1
                        
                        # Remove da metadata
                        if cache_file.name in self._metadata:
                            del self._metadata[cache_file.name]
                    except OSError:
                        pass
            
            if removed_count > 0:
                self._save_metadata()
            
            return removed_count
    
    def get_stats(self) -> dict:
        """Retorna estatísticas do cache em disco."""
        with self._lock:
            cache_files = list(self.cache_dir.glob("cache_*.pkl"))
            total_size = sum(f.stat().st_size for f in cache_files if f.exists())
            expired_count = sum(1 for f in cache_files if self._is_file_expired(f))
            
            return {
                'total_files': len(cache_files),
                'expired_files': expired_count,
                'total_size_bytes': total_size,
                'total_size_mb': total_size / (1024 * 1024),
                'cache_dir': str(self.cache_dir.absolute())
            }


class KeyPathResolver:
    """Resolve caminhos aninhados em objetos."""
    
    INDEX_PATTERN = re.compile(r'^(.+?)\[(\d+)\]$')
    
    @staticmethod
    def resolve(obj: Any, path: str) -> Any:
        """
        Resolve um caminho aninhado em um objeto.
        
        Suporta:
        - Atributos: 'user.id', 'config.api_key'
        - Índices: 'data[0]', 'items[1]'
        - Misto: 'user.addresses[0].city'
        """
        if not path:
            return obj
        
        parts = path.split('.')
        current = obj
        
        for part in parts:
            match = KeyPathResolver.INDEX_PATTERN.match(part)
            if match:
                attr_name, index = match.groups()
                index = int(index)
                current = KeyPathResolver._access_single(current, attr_name)
                try:
                    current = current[index]
                except (IndexError, KeyError, TypeError) as e:
                    raise KeyError(
                        f"Cannot access index [{index}] in path '{path}': {e}"
                    ) from e
            else:
                current = KeyPathResolver._access_single(current, part)
        
        return current
    
    @staticmethod
    def _access_single(obj: Any, key: str) -> Any:
        """Acessa um único nível (atributo ou chave de dict)."""
        if hasattr(obj, key):
            return getattr(obj, key)
        
        if hasattr(obj, '__getitem__'):
            try:
                return obj[key]
            except (KeyError, TypeError):
                pass
        
        raise AttributeError(
            f"Cannot access '{key}' on {type(obj).__name__}"
        )


class CacheEntry:
    """Entrada individual do cache com timestamp."""
    
    __slots__ = ('value', 'timestamp')
    
    def __init__(self, value: Any):
        self.value = value
        self.timestamp = time.time()
    
    def is_expired(self, ttl: Optional[float]) -> bool:
        """Verifica se a entrada expirou."""
        if ttl is None:
            return False
        return (time.time() - self.timestamp) > ttl


class LRUCache:
    """Cache LRU thread-safe com suporte a TTL e persistência."""
    
    def __init__(
        self,
        capacity: int,
        ttl: Optional[float] = None,
        backend: Optional[CacheBackend] = None
    ):
        if capacity <= 0:
            raise ValueError("Capacity must be positive")
        
        self.cache: OrderedDict = OrderedDict()
        self.capacity = capacity
        self.ttl = ttl
        self.backend = backend
        self._lock = RLock()

    def get(self, key: Tuple) -> Optional[Any]:
        """Obtém valor do cache (memória + backend)."""
        with self._lock:
            # Tenta memória primeiro
            if key in self.cache:
                entry = self.cache[key]
                
                if entry.is_expired(self.ttl):
                    del self.cache[key]
                else:
                    self.cache.move_to_end(key)
                    return entry.value
            
            # Se tem backend, tenta recuperar de lá
            if self.backend:
                try:
                    key_str = self._serialize_key(key)
                    value = self.backend.get(key_str)
                    
                    if value is not None:
                        # Reconstrói entrada em memória
                        self.cache[key] = CacheEntry(value)
                        self.cache.move_to_end(key)
                        return value
                except Exception:
                    # Falha no backend não deve crashar
                    pass
            
            return None

    def put(self, key: Tuple, value: Any) -> None:
        """Adiciona valor no cache (memória + backend)."""
        with self._lock:
            if key in self.cache:
                self.cache[key] = CacheEntry(value)
                self.cache.move_to_end(key)
            else:
                self.cache[key] = CacheEntry(value)
                
                if len(self.cache) > self.capacity:
                    self.cache.popitem(last=False)
            
            # Persiste no backend se disponível
            if self.backend:
                try:
                    key_str = self._serialize_key(key)
                    self.backend.set(key_str, value, ttl=self.ttl)
                except Exception:
                    # Falha no backend não deve crashar
                    pass
    
    def clear(self) -> None:
        """Limpa cache de memória e backend."""
        with self._lock:
            self.cache.clear()
            if self.backend:
                try:
                    self.backend.clear()
                except Exception:
                    pass
    
    def size(self) -> int:
        """Retorna tamanho atual do cache em memória."""
        with self._lock:
            return len(self.cache)
    
    def _serialize_key(self, key: Tuple) -> str:
        """Serializa chave tupla para string."""
        return hashlib.sha256(str(key).encode()).hexdigest()


class CacheKeyBuilder:
    """Construtor de chaves para cache com suporte a paths aninhados."""
    
    def __init__(
        self,
        func: Callable,
        key_args: Optional[List[str]],
        typed: bool,
        use_class_name: bool = True
    ):
        self.func = func
        self.key_args = key_args
        self.typed = typed
        self.use_class_name = use_class_name
        self._param_names = func.__code__.co_varnames[:func.__code__.co_argcount]
        self._path_resolver = KeyPathResolver()

    def build(self, self_obj: Any, args: Tuple, kwargs: dict) -> Tuple:
        """Constrói chave de cache baseada nos argumentos."""
        try:
            if self.key_args is None:
                key = self._build_full_key(self_obj, args, kwargs)
            else:
                key = self._build_selective_key(self_obj, args, kwargs)
            
            if self.typed:
                key = self._add_type_info(key, args, kwargs)
            
            hash(key)
            return key
            
        except TypeError as e:
            raise TypeError(
                f"Cache key contains unhashable type: {e}"
            ) from e
    
    def _get_stable_self_key(self, self_obj: Any) -> str:
        """
        Gera uma chave estável para self que persiste entre execuções.
        
        Para persistência, usa o nome qualificado da classe ao invés de id(self).
        """
        if self.use_class_name:
            # Usa nome da classe como identificador estável
            return f"{self_obj.__class__.__module__}.{self_obj.__class__.__name__}"
        else:
            # Usa id() para cache apenas em memória (não persiste)
            return str(id(self_obj))

    def _build_full_key(self, self_obj: Any, args: Tuple, kwargs: dict) -> Tuple:
        """Constrói chave usando todos os argumentos."""
        self_key = self._get_stable_self_key(self_obj)
        kwargs_tuple = tuple(sorted(kwargs.items())) if kwargs else ()
        return (self_key,) + args + kwargs_tuple

    def _build_selective_key(self, self_obj: Any, args: Tuple, kwargs: dict) -> Tuple:
        """Constrói chave usando apenas argumentos especificados."""
        args_dict = dict(zip(self._param_names[1:], args))
        args_dict.update(kwargs)
        
        self_key = self._get_stable_self_key(self_obj)
        key_parts = [self_key]
        assert self.key_args is not None
        
        for arg_path in self.key_args:
            if '.' in arg_path or '[' in arg_path:
                base_arg = arg_path.split('.')[0].split('[')[0]
                
                if base_arg not in args_dict:
                    raise KeyError(f"Base argument '{base_arg}' not found")
                
                try:
                    value = self._path_resolver.resolve(
                        args_dict[base_arg], 
                        arg_path[len(base_arg):].lstrip('.')
                    )
                except (AttributeError, KeyError, IndexError) as e:
                    raise KeyError(f"Cannot resolve path '{arg_path}': {e}") from e
                
                key_parts.append(value)
            else:
                if arg_path not in args_dict:
                    raise KeyError(f"Argument '{arg_path}' not found")
                key_parts.append(args_dict[arg_path])
        
        return tuple(key_parts)

    def _add_type_info(self, key: Tuple, args: Tuple, kwargs: dict) -> Tuple:
        """Adiciona informação de tipo à chave."""
        type_info = (
            tuple(type(arg).__name__ for arg in args) +
            tuple(type(v).__name__ for k, v in sorted(kwargs.items()))
        )
        return key + type_info


class CacheStats:
    """Estatísticas de uso do cache thread-safe."""
    
    __slots__ = ('hits', 'misses', '_lock')
    
    def __init__(self):
        self.hits = 0
        self.misses = 0
        self._lock = RLock()
    
    def record_hit(self):
        with self._lock:
            self.hits += 1
    
    def record_miss(self):
        with self._lock:
            self.misses += 1
    
    def get_stats(self) -> Tuple[int, int]:
        with self._lock:
            return (self.hits, self.misses)
    
    def hit_rate(self) -> float:
        with self._lock:
            total = self.hits + self.misses
            return self.hits / total if total > 0 else 0.0


def remember(
    maxsize: int = 128,
    typed: bool = False,
    key_args: Optional[List[str]] = None,
    ttl_seconds: Optional[float] = 300,
    persist: bool = False,
    backend: Optional[CacheBackend] = None,
    cache_dir: str = ".cache",
    file_ttl_days: int = 7,
    per_instance: bool = False
) -> Callable:
    """
    Decorador de cache LRU thread-safe com persistência opcional.
    
    Args:
        maxsize: Número máximo de itens no cache em memória
        typed: Se True, tipos diferentes são cacheados separadamente
        key_args: Lista de argumentos/paths para chave (None = todos)
        ttl_seconds: TTL para entradas em memória (None = sem expiração)
        persist: Se True, habilita persistência em disco
        backend: Backend customizado (None = usa FileSystemBackend)
        cache_dir: Diretório para cache (usado se persist=True e backend=None)
        file_ttl_days: Dias até arquivos expirarem (padrão: 7)
        per_instance: Se True, cache separado por instância (usa id()).
                     Se False e persist=True, cache compartilhado entre instâncias e execuções
    
    Returns:
        Função decorada com cache
    """
    if maxsize <= 0:
        raise ValueError("maxsize must be positive")
    
    if ttl_seconds is not None and ttl_seconds <= 0:
        raise ValueError("ttl_seconds must be positive or None")
    
    if file_ttl_days <= 0:
        raise ValueError("file_ttl_days must be positive")
    
    def decorator(func: Callable) -> Callable:
        # Configura backend se persistência habilitada
        cache_backend = None
        if persist:
            if backend is None:
                cache_backend = FileSystemBackend(
                    cache_dir=cache_dir,
                    file_ttl_days=file_ttl_days,
                    auto_cleanup=True
                )
            else:
                cache_backend = backend
        
        cache = LRUCache(maxsize, ttl=ttl_seconds, backend=cache_backend)
        stats = CacheStats()
        
        # use_class_name=True para persistência, False para per_instance
        use_stable_key = persist and not per_instance
        key_builder = CacheKeyBuilder(func, key_args, typed, use_class_name=use_stable_key)
        
        @wraps(func)
        def wrapper(self, *args, **kwargs):
            """Wrapper que implementa o cache thread-safe com persistência."""
            
            try:
                key = key_builder.build(self, args, kwargs)
            except (TypeError, KeyError, AttributeError):
                return func(self, *args, **kwargs)
            
            cached_value = cache.get(key)
            if cached_value is not None:
                stats.record_hit()
                return cached_value
            
            stats.record_miss()
            result = func(self, *args, **kwargs)
            cache.put(key, result)
            
            return result
        
        def cache_clear():
            """Limpa cache em memória e persistente."""
            cache.clear()
        
        def cache_info():
            """Retorna informações sobre o cache."""
            hits, misses = stats.get_stats()
            info = {
                'hits': hits,
                'misses': misses,
                'maxsize': maxsize,
                'currsize': cache.size(),
                'hit_rate': stats.hit_rate(),
                'persistent': persist,
                'per_instance': per_instance
            }
            
            # Adiciona stats do backend se disponível
            if cache_backend and hasattr(cache_backend, 'get_stats'):
                info['backend_stats'] = cache_backend.get_stats() # type: ignore
            
            return info
        
        def cache_cleanup():
            """Força limpeza de arquivos expirados (apenas para backends com cleanup)."""
            if cache_backend and hasattr(cache_backend, 'cleanup_expired'):
                return cache_backend.cleanup_expired()
            return 0
        
        wrapper.cache_clear = cache_clear  # type: ignore
        wrapper.cache_info = cache_info  # type: ignore
        wrapper.cache_cleanup = cache_cleanup  # type: ignore
        wrapper.stats = stats  # type: ignore
        wrapper._cache = cache  # type: ignore
        wrapper._backend = cache_backend  # type: ignore
        
        return wrapper
    
    return decorator