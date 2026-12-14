"""Optional helper: download the Olist dataset with kagglehub into data/raw/.

Usage:
    pip install kagglehub
    python src/download_data.py

You need a free Kaggle account. If kagglehub asks you to log in, follow its
prompt, or download the zip manually from
https://www.kaggle.com/datasets/olistbr/brazilian-ecommerce and unzip the CSVs
into data/raw/. The geolocation file is not used and can be left out.
"""
import shutil

from config import RAW_DIR, REQUIRED_FILES


def main() -> None:
    import kagglehub  # imported globally

    path = kagglehub.dataset_download("olistbr/brazilian-ecommerce")
    RAW_DIR.mkdir(parents=True, exist_ok=True)
    for name in REQUIRED_FILES:
        shutil.copy(f"{path}/{name}", RAW_DIR / name)
        print("copied", name)
    print("Done. Raw files are in", RAW_DIR)


if __name__ == "__main__":
    main()
