from infraestructure.database import DB
from interfaces.taxonomy import TaxonomyProvider


class SqlTaxonomyProvider(TaxonomyProvider):
    def __init__(self, db: DB):
        super().__init__()
        self.db = db
    
    def _get_taxonomy_json(self, question_id: str, job_id: int) -> dict:
        """Fetch taxonomy labels as { categoria: subcategoria { id, name } }"""
        
        # get id, name
        categories = self.db.query(
            "SELECT codigo AS id, valor AS name FROM Agrupamento WHERE job = ? AND pergunta = ?",
            (job_id, question_id)
        )

        # get id, name, category_id
        subcategories = self.db.query(
            "SELECT codigo AS category_id, subcodigo AS id, valor AS name FROM SubAgrupamento WHERE job = ? AND pergunta = ?",
            (job_id, question_id)
        )
        
        id_to_name = {category['id']: category['name'] for category in categories}

        taxonomy_data = {}
        
        for category in categories:
            taxonomy_data[category['name']] = []

        for label in subcategories:
            category = id_to_name.get(label['category_id'])
            assert category is not None
            taxonomy_data[category].append({
                'name' : label['name'],
                'id'   : label['id'],
            })

        return taxonomy_data
