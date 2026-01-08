from __future__ import annotations

from typing import Optional


def fetch_batch_query(limit: Optional[int] = None) -> str:
        top_clause = f"TOP ({limit})" if limit is not None else ""
        
        return f"""
            WITH tasks AS (
                SELECT {top_clause}
                    j.id AS job_id,
                    CAST(j.vectorstore AS VARCHAR) AS vector_store_id,
                    j.similaridade AS desired_similarity,
                    j.empresa AS company,
                    j.ContextoJob AS context,
                    jp.pergunta AS question,
                    jp.GeraScore AS should_generate_score,
                    jp.ContextoPergunta AS question_context,
                    c.id AS comment_id,
                    c.comentario AS comment,
                    c.flag AS status,
                    c.dtinclusao AS timestamp,
                    e.chave AS openai_api_key
                FROM Jobs AS j WITH (NOLOCK)
                INNER JOIN Job_perguntas AS jp WITH (NOLOCK)
                    ON j.id = jp.job
                INNER JOIN Comentarios AS c WITH (NOLOCK)
                    ON j.id = c.job AND jp.pergunta = c.pergunta
                INNER JOIN Empresas AS e WITH (NOLOCK)
                    ON j.empresa = e.nome
                WHERE j.Ativo = 1
                    AND c.flag = 0
                    AND EXISTS (
                        SELECT 1 
                        FROM Agrupamento a1 WITH (NOLOCK)
                        WHERE a1.job = j.id 
                        AND a1.pergunta = jp.pergunta
                    )
                    AND EXISTS (
                        SELECT 1 
                        FROM SubAgrupamento s1 WITH (NOLOCK)
                        WHERE s1.job = j.id 
                        AND s1.pergunta = jp.pergunta
                    )
            )
            SELECT
                task.comment_id,
                task.comment,
                task.company,
                task.context,
                task.desired_similarity,
                task.job_id,
                task.openai_api_key,
                task.question_context,
                task.question,
                task.should_generate_score,
                task.vector_store_id
            FROM tasks AS task
            ORDER BY task.timestamp ASC,
                task.comment DESC
        """.strip()