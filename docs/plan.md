# Implementation plan

The prototype is based on the requirements and logical model
defined in the previous homework assignments.

## 1. Database and project setup

- Set up the Django project and PostgreSQL database.
- Implement the eleven entities from the ER diagram.
- Define relationships and validation rules.
- Add sample products and compatibility rules.

## 2. Product catalogue and authentication

- Implement the catalogue and product details pages.
- Allow customers to search, filter and sort products.
- Display prices, product characteristics and availability.
- Implement registration, login and customer profiles.

## 3. Shopping cart and recommendations

- Allow customers to add and remove products and change quantities.
- Calculate the total price and applicable discounts.
- Preserve the shopping cart after login.
- Recommend compatible products based on predefined rules.
- Record displayed and accepted recommendations.

For example, adding a red Hario V60 dripper of size 02
triggers a recommendation for matching paper filters.

## 4. Orders and payment

- Require authentication before checkout.
- Collect delivery information.
- Display the order summary.
- Simulate successful and unsuccessful payments.
- Create the order, payment and shipment after successful payment.
- Update product stock.

## 5. Delivery

- Allow customers to track their orders.
- Allow administrators to update shipment statuses.
- Record unsuccessful delivery attempts.
- Cancel the shipment after three unsuccessful attempts.

## 6. Administration and reporting

Use Django administration to manage products, categories,
stock, discounts and compatibility rules.

Provide monthly reports for the following indicators:

- Share of online orders
- Average order processing time
- Average order value
- Recommendation effectiveness

## Prototype limitations

The prototype uses simulated payments and manual shipment
updates. Integration with external payment providers and
courier services is outside its scope.

Sample data is used instead of importing historical orders
from Instagram.