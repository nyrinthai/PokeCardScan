import argparse
import sqlite3
from contextlib import closing
from pathlib import Path

import imagehash
from PIL import Image

from paths import DEFAULT_DATABASE


class CatalogError(ValueError):
    pass


def read_references(database):
    path = Path(database).resolve()
    if not path.is_file():
        raise CatalogError(f"Missing catalog: {path}. Run import_set.py and generate_fingerprints.py.")
    try:
        with closing(sqlite3.connect(f"{path.as_uri()}?mode=ro", uri=True)) as connection:
            references = connection.execute(
                """SELECT product_id, name, collector_number, fingerprint_blob
                FROM fingerprints
                JOIN card_images USING (image_id)
                JOIN cards USING (product_id)
                WHERE algorithm = 'phash' AND region = 'full'"""
            ).fetchall()
    except sqlite3.Error as error:
        raise CatalogError(f"Could not read catalog {path}: {error}") from error
    if not references:
        raise CatalogError(f"No reference fingerprints in {path}. Run generate_fingerprints.py.")
    for product_id, _, _, fingerprint_blob in references:
        if not isinstance(fingerprint_blob, bytes) or len(fingerprint_blob) != 32:
            raise CatalogError(
                f"Expected a 256-bit fingerprint for product {product_id}; "
                "regenerate reference fingerprints"
            )
    return references


def match_card(image, database):
    query_hash = imagehash.phash(image, hash_size=16)
    matches = []
    for product_id, name, collector_number, fingerprint_blob in read_references(database):
        reference_hash = imagehash.hex_to_hash(fingerprint_blob.hex())
        distance = int(query_hash - reference_hash)
        matches.append((distance, product_id, name, collector_number))

    matches.sort()
    return matches


def main():
    parser = argparse.ArgumentParser(description="Match a cropped card photo")
    parser.add_argument("--database", type=Path, default=DEFAULT_DATABASE)
    parser.add_argument("image", type=Path)
    args = parser.parse_args()

    try:
        with Image.open(args.image) as image:
            matches = match_card(image, args.database)
    except (OSError, CatalogError) as error:
        parser.exit(1, f"{error}\n")

    for rank, match in enumerate(matches[:5], start=1):
        distance, product_id, name, collector_number = match
        print(rank, name, collector_number, product_id, distance)


if __name__ == "__main__":
    main()
