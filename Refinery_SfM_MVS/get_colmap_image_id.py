"""Print the COLMAP database ID for an image name."""

import argparse
import sqlite3


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("database")
    parser.add_argument("image_name")
    args = parser.parse_args()
    with sqlite3.connect(args.database) as connection:
        row = connection.execute(
            "SELECT image_id FROM images WHERE name = ?", (args.image_name,)
        ).fetchone()
    if row is None:
        raise SystemExit(f"image not in COLMAP database: {args.image_name}")
    print(row[0])


if __name__ == "__main__":
    main()
