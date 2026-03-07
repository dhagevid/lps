# backend/data_import_utility.py
import os
import zipfile
import shutil
import tempfile
from import_csv_master import import_csv_data
from app_factory import create_app
from models import db, MasterData

def process_zip_dataset(zip_path):
    """
    Utility to unzip a dataset and import any CSV files found inside.
    """
    if not os.path.exists(zip_path):
        print(f"Error: Zip file not found at {zip_path}")
        return

    # Create a temporary directory to extract contents
    temp_dir = tempfile.mkdtemp()
    print(f"Extracting {zip_path} to {temp_dir}...")

    try:
        with zipfile.ZipFile(zip_path, 'r') as zip_ref:
            zip_ref.extractall(temp_dir)
        
        # Walk through the unzipped files and find CSVs
        found_any = False
        for root, dirs, files in os.walk(temp_dir):
            for file in files:
                if file.lower().endswith('.csv'):
                    file_path = os.path.join(root, file)
                    print(f"\nFound CSV: {file}. Starting import...")
                    import_csv_data(file_path)
                    found_any = True
                elif file.lower().endswith('.xlsx'):
                    print(f"\nFound Excel: {file}. Note: Use the Web UI 'Master Data' upload for Excel files.")
        
        if not found_any:
            print("No compatible CSV files found inside the ZIP.")
            
    except Exception as e:
        print(f"Error during extraction/import: {e}")
    finally:
        # Cleanup
        shutil.rmtree(temp_dir)
        print("\nTemporary files cleaned up.")

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python data_import_utility.py <path_to_zip_file>")
    else:
        process_zip_dataset(sys.argv[1])
