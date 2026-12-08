
from datetime import datetime


class EdgeDevice:

    def __init__(self, device_name="SmartCart Local Edge Device"):
        self.device_name = device_name

    # Monitor inventory locally
    def check_inventory(self, products):

        print("\n===================================")
        print("       SMARTCART EDGE DEVICE")
        print("===================================")

        print("Device:", self.device_name)
        print("Time:", datetime.now().strftime("%d-%m-%Y %H:%M:%S"))

        alerts = []

        for product in products:

            product_name = product["product_name"]
            stock = product["stock"]
            reorder_level = product["reorder_level"]

            print("\nProduct:", product_name)
            print("Available Stock:", stock)
            print("Reorder Level:", reorder_level)

            if stock <= reorder_level:

                message = (
                    product_name
                    + " needs restocking!"
                )

                alerts.append(message)

                print("Status: LOW STOCK ALERT")

            else:

                print("Status: Stock Available")

        print("\n===================================")
        print("           EDGE REPORT")
        print("===================================")

        if alerts:

            for alert in alerts:
                print("ALERT:", alert)

        else:

            print("All products have sufficient stock.")

        print("===================================")

        return alerts


# Test edge device independently
if __name__ == "__main__":

    sample_inventory = [
        {
            "product_name": "Smartphone",
            "stock": 20,
            "reorder_level": 5
        },
        {
            "product_name": "Laptop",
            "stock": 10,
            "reorder_level": 3
        },
        {
            "product_name": "Headphones",
            "stock": 4,
            "reorder_level": 5
        }
    ]

    edge_device = EdgeDevice()

    edge_device.check_inventory(sample_inventory)
