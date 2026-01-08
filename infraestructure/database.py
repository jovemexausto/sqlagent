import os
from typing import TypeVar, Type, List, Optional, Union, Callable
from contextlib import contextmanager
from functools import wraps
from dataclasses import is_dataclass, fields
from threading import local
import pyodbc

try:
    from pydantic import BaseModel
    PYDANTIC_AVAILABLE = True
except ImportError:
    BaseModel = None
    PYDANTIC_AVAILABLE = False


T = TypeVar('T')


class DB:
    """Modern SQL connector with automatic connection management."""
    
    _instance = None
    _thread_local = local()
    
    def __init__(self, connection_string: Optional[str] = None, backend: str = 'pyodbc'):
        """
        Initialize database connection.
        
        Args:
            connection_string: Database connection string
            backend: 'pyodbc', 'sqlite3', or other DB-API 2.0 module
        """
        self.connection_string: str = connection_string or os.getenv('DB_CONNECTION_STRING') or ""
        if not self.connection_string:
            raise ValueError("Connection string is required and not provided")
        self.backend = backend
        self._pool = []
        self._pool_size = 5
        DB._instance = self
    
    @classmethod
    def get(cls) -> 'DB':
        """Get the database instance."""
        if cls._instance is None:
            raise RuntimeError("Database not initialized. Call DB(...) first.")
        return cls._instance
    
    def _get_connection(self):
        """Get or create connection."""
        if hasattr(self._thread_local, 'connection') and self._thread_local.connection:
            return self._thread_local.connection
        
        if self._pool:
            conn = self._pool.pop()
        elif self.backend == 'pyodbc':
            conn = pyodbc.connect(self.connection_string)
        elif self.backend == 'sqlite3':
            import sqlite3
            conn = sqlite3.connect(self.connection_string)
        else:
            raise ValueError(f"Unsupported backend: {self.backend}")
        
        self._thread_local.connection = conn
        return conn
    
    def _release_connection(self):
        """Release connection back to pool."""
        if hasattr(self._thread_local, 'connection') and self._thread_local.connection:
            conn = self._thread_local.connection
            if len(self._pool) < self._pool_size:
                self._pool.append(conn)
            else:
                conn.close()
            self._thread_local.connection = None
    
    @contextmanager
    def transaction(self):
        """Transaction context with auto-commit/rollback."""
        conn = self._get_connection()
        cursor = conn.cursor()
        try:
            yield cursor
            conn.commit()
        except Exception:
            conn.rollback()
            raise
        finally:
            cursor.close()
    
    def query(
        self,
        sql: str,
        params: Optional[tuple]  = None,
        model: Optional[Type[T]] = None
    ) -> List[T]:
        """
        Execute SELECT query and return typed results.
        
        Args:
            sql: SQL query string
            params: Query parameters
            model: Pydantic model or dataclass
            
        Returns:
            List of typed models or dicts
        """
        with self.transaction() as cursor:
            cursor.execute(sql, params or ())
            columns = [desc[0] for desc in cursor.description]
            rows = cursor.fetchall()
            
            if not model:
                return [dict(zip(columns, row)) for row in rows] # type: ignore
            
            return [self._to_model(dict(zip(columns, row)), model) for row in rows]
    
    def one(
        self,
        sql: str,
        params: Optional[tuple] = None,
        model: Optional[Type[T]] = None
    ) -> Optional[Union[T, dict]]:
        """Query and return single result."""
        results = self.query(sql, params, model)
        return results[0] if results else None
    
    def execute(self, sql: str, params: Optional[tuple] = None) -> int:
        """Execute INSERT/UPDATE/DELETE and return affected rows."""
        with self.transaction() as cursor:
            cursor.execute(sql, params or ())
            return cursor.rowcount
    
    def execute_many(self, sql: str, params_list: List[tuple]) -> int:
        """Execute batch operations."""
        with self.transaction() as cursor:
            cursor.executemany(sql, params_list)
            return cursor.rowcount
    
    @staticmethod
    def _to_model(data: dict, model: Type[T]) -> T:
        """Convert dict to typed model."""
        if PYDANTIC_AVAILABLE and BaseModel is not None and issubclass(model, BaseModel):
            return model(**data)
        elif is_dataclass(model):
            field_names = {f.name for f in fields(model)}
            filtered = {k: v for k, v in data.items() if k in field_names}
            return model(**filtered)
        else:
            raise ValueError(f"Model must be Pydantic or dataclass, got {model}")
    
    def __enter__(self):
        self._get_connection()
        return self
    
    def __exit__(self, exc_type, exc_val, exc_tb):
        self._release_connection()


def sql(func: Callable) -> Callable:
    """
    Decorator for database operations.
    Automatically manages connections and injects db.
    
    Usage:
        @sql
        def get_users(db):
            return db.query("SELECT * FROM users", model=User)
    """
    @wraps(func)
    def wrapper(*args, **kwargs):
        db = DB.get()
        with db:
            return func(db, *args, **kwargs)
    return wrapper