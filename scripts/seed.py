import argparse

from sqlalchemy import text

from app.database import Base, engine


SEED_SQL = """
INSERT INTO products (id, name, category, price, created_at, updated_at)
SELECT
    gen_random_uuid(),
    'Product ' || n,
    (ARRAY['electronics', 'books', 'home', 'sports', 'clothing'])[1 + (n % 5)],
    round((5 + random() * 995)::numeric, 2),
    now() - (n * interval '1 second'),
    now() - (n * interval '1 second')
FROM generate_series(1, :count) AS n
"""


def main() -> None:
    parser = argparse.ArgumentParser(description="Seed products with one set-based query.")
    parser.add_argument("--count", type=int, default=200_000)
    parser.add_argument("--clear", action="store_true")
    args = parser.parse_args()

    if args.count < 1:
        parser.error("--count must be positive")

    Base.metadata.create_all(bind=engine)
    with engine.begin() as connection:
        if args.clear:
            connection.execute(text("TRUNCATE TABLE products"))
        connection.execute(text(SEED_SQL), {"count": args.count})

    print(f"Seeded {args.count:,} products.")


if __name__ == "__main__":
    main()

