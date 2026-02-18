# Changes in Product Categories (ProductCategory)

Updates have been made to the Products module to allow the assignment of specific accounting accounts to product categories, enabling accounting automation.

## Summary of Changes

5 new optional columns were added to the `ProductCategory` model to configure accounting accounts for purchases, sales, and costs.

## Database Changes

The `product_categories` table was modified by adding the following columns (all are Foreign Keys to `accounts.id`):

1.  `purchase_iva_account_id`
2.  `purchase_iva_0_account_id`
3.  `sale_iva_account_id`
4.  `sale_iva_0_account_id`
5.  `cost_account_id`

## API Changes (Schemas)

The Product Categories endpoint now allows reading and writing these accounts.

### Response (`ProductCategoryResponse`)

Includes the IDs, codes, and names of the associated accounts:

- `purchase_iva_account_code` / `_name`
- `purchase_iva_0_account_code` / `_name`
- `sale_iva_account_code` / `_name`
- `sale_iva_0_account_code` / `_name`
- `cost_account_code` / `_name`

### Create and Update (`ProductCategoryCreate` / `ProductCategoryUpdate`)

- Allows sending the IDs of these accounts for assignment.

## Update Instructions

To apply these changes to an existing database, run the migration script:

```bash
python update_product_category_schema.py
```
