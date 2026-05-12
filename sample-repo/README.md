# Product Ordering System

A full-featured product ordering system — the target codebase for the AI-DLC demo.
When AI agents process requirements, their code changes are applied to this system.

## Features

- 55 products across 8 categories with images, prices, and stock levels
- Customer management with addresses
- Order creation with stock validation and automatic total calculation
- Order status tracking (pending → confirmed → processing → shipped → delivered)
- Product search, filtering by category/price/stock
- Dashboard with aggregate stats
- Built-in storefront UI at `/`

## Quick Start

```bash
pip install -r requirements.txt
uvicorn src.app:app --port 8080
# Open http://localhost:8080
```

## API Endpoints

| Method | Endpoint | Description |
|--------|----------|-------------|
| GET | `/` | Storefront UI |
| GET | `/health` | Health check |
| GET | `/api/products/` | List products (filter: category, search, price, stock) |
| GET | `/api/products/categories` | List categories with counts |
| GET | `/api/products/{id}` | Get product |
| POST | `/api/products/` | Create product |
| PATCH | `/api/products/{id}` | Update product |
| GET | `/api/customers/` | List customers |
| POST | `/api/customers/` | Create customer |
| GET | `/api/orders/` | List orders |
| POST | `/api/orders/` | Create order (validates stock) |
| PATCH | `/api/orders/{id}/status` | Update order status |
| GET | `/api/dashboard/` | Aggregate stats |
