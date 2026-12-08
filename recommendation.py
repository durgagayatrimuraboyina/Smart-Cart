
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity


products = [
    {
        "id": 1,
        "name": "Smartphone",
        "category": "Electronics",
        "description": "Electronics technology smart digital device mobile camera"
    },
    {
        "id": 2,
        "name": "Laptop",
        "category": "Electronics",
        "description": "Electronics technology computer digital device productivity"
    },
    {
        "id": 3,
        "name": "Headphones",
        "category": "Accessories",
        "description": "Electronics technology audio digital device music sound"
    }
]


product_texts = [
    product["name"] + " " +
    product["category"] + " " +
    product["description"]
    for product in products
]


vectorizer = TfidfVectorizer()
product_vectors = vectorizer.fit_transform(product_texts)

similarity_matrix = cosine_similarity(product_vectors)


def get_recommendations(product_id, limit=2):

    product_index = next(
        (i for i, product in enumerate(products)
         if product["id"] == product_id),
        None
    )

    if product_index is None:
        return []

    similar_indices = similarity_matrix[product_index].argsort()[::-1]

    recommendations = []

    for index in similar_indices:

        if index != product_index:
            recommendations.append(products[index])

        if len(recommendations) == limit:
            break

    return recommendations
