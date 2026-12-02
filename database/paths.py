from pathlib import Path


DATABASE_DIR = Path(__file__).resolve().parent
DEFAULT_DATABASE = DATABASE_DIR / "catalog.sqlite3"
DEFAULT_WEIGHTS = DATABASE_DIR / "models" / "card_pose_yolov8n.pt"
