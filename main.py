from typing import List
from infraestructure.database import DB
from infraestructure.result_queue import AsyncResultQueue
from models.cost import Usage, calculate_total_cost
from models.labeling import Label
from models.result import Result
from models.sentiment import Sentiment
from models.task import Task
from providers import SqlTaskProvider
from providers.ai import OpenaiModelProvider
from providers.taxonomy import SqlTaxonomyProvider
from services.task_classifier import TaskClassifier
from langchain_community.callbacks import get_openai_callback

async def main():
    model = OpenaiModelProvider()
    task_provider = SqlTaskProvider(DB.get())
    taxonomy_provider = SqlTaxonomyProvider(DB.get())


    def classify_fn(task: Task) -> Result:
        usages    : List[Usage] = []
        labels    : List[Label] = []
        embedding : list[float] = []
        sentiment : Sentiment   = Sentiment()

        # 1. Obetemos o LC para a terefa atual
        taxonomy = taxonomy_provider.get_taxonomy_for_task(task)

        # 2. Obtemos embedding para pesquisas de similaridade e economia na API
        embedding = model.extract_embedding(task)

        # 3. Inferimos as labels e obtemos o custo
        # Como predict_labels pode ser cacheada usamos 'tracker' identificar um cache hit
        # Pois se usage.total_tokens for diferente de tracker.total_tokens e este for zero
        # Sabemos que não ocorreu requisição à API da OpenAI
        with get_openai_callback() as tracker:
            labels_prediction = model.predict_labels(task, taxonomy)
            usages.append(Usage().update(tracker).for_task(task))
            labels.extend(labels_prediction.labels)
      

        # 4. Inferencia e custo de sentimento
        with get_openai_callback() as tracker:
            # 5. Analise sentimento apenas se necessário
            if task.should_generate_score:
                usages.append(Usage().update(tracker).for_task(task))
                # sentiment_prediction, usage = model.predict_sentiment(task)
                # usages.append(usage)
                ...


        total_cost = calculate_total_cost(usages)
        result = Result(task, labels, sentiment, embedding, total_cost)

        return result
    
    task_classifier   = TaskClassifier(
        task_provider     = task_provider,
        taxonomy_provider = taxonomy_provider,
        result_queue      = AsyncResultQueue(flush_callback=task_provider.save_results),
        classify_fn       = classify_fn,
        batch_size        = 10,
    )

    await task_classifier.run()


if __name__ == "__main__":
    # setup the database connection
    DB()
    # run the app entry point
    import asyncio
    asyncio.run(main())
