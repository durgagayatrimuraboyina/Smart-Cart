
import pandas as pd
from sklearn.linear_model import LinearRegression


# Historical product sales dataset
sales_data = {
    "day": [1, 2, 3, 4, 5, 6, 7, 8, 9, 10,
            11, 12, 13, 14, 15],

    "smartphone_sales": [5, 6, 5, 7, 8, 7, 9, 8, 10, 9,
                         11, 10, 12, 11, 13],

    "laptop_sales": [2, 3, 2, 3, 4, 3, 4, 5, 4, 5,
                     6, 5, 6, 7, 6],

    "headphones_sales": [4, 5, 4, 6, 5, 7, 6, 8, 7, 9,
                         8, 10, 9, 11, 10]
}


# Convert sales data into a DataFrame
df = pd.DataFrame(sales_data)


def predict_demand(product_name, future_days=7):

    column_name = product_name.lower() + "_sales"

    if column_name not in df.columns:
        return None

    # Prepare training data
    X = df[["day"]]
    y = df[column_name]

    # Train Linear Regression model
    model = LinearRegression()
    model.fit(X, y)

    # Predict future sales
    future_day = pd.DataFrame({
        "day": list(range(16, 16 + future_days))
    })

    predictions = model.predict(future_day)

    # Convert predictions into whole numbers
    predictions = [
        max(0, round(value))
        for value in predictions
    ]

    return {
        "product": product_name.title(),
        "predictions": predictions,
        "total_predicted_demand": sum(predictions)
    }


# Test the model
if __name__ == "__main__":

    for product in ["smartphone", "laptop", "headphones"]:

        result = predict_demand(product)

        print("\nProduct:", result["product"])
        print("Next 7 Days Predictions:", result["predictions"])
        print("Total Predicted Demand:", result["total_predicted_demand"])
