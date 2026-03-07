import os
import csv
from app_factory import create_app
from models import db, MasterData, CarModel

def import_csv_data(csv_path):
    """Import master data from a combined CSV file into the database.
    
    The CSV has columns:
      Model, Part Number, SAP Part Number, Description, 
      Strokes Per Part, Machine, Material Thickness, 
      Sheet Width, Sheet Length, Grade, Type
    """
    app = create_app()
    with app.app_context():
        if not os.path.exists(csv_path):
            print(f"Error: File not found at {csv_path}")
            return

        print(f"Importing data from {csv_path}...")
        
        # Standard headers for UI display consistency
        id_heads = ["PART NUMBER", "SAP PART #", "DESCRIPTION"]
        prod_heads = ["Strokes/Part", "320T", "200T", "160T", "110T", "80T", "63T", "Machine", "Part Wt.", "Per Day Req"]
        mat_heads = ["RM Thk mm", "Sheet Width", "Sheet Length", "No of comp per sheet", "RM SIZE", "RM Grade", "Act RM Sizes"]

        with open(csv_path, mode='r', encoding='utf-8-sig') as f:
            reader = csv.DictReader(f)
            
            imported_count = 0
            skipped_count = 0
            
            for row in reader:
                model_name = row.get('Model', '').strip()
                if not model_name:
                    continue
                
                # 1. Ensure CarModel exists
                cm = CarModel.query.filter_by(name=model_name).first()
                if not cm:
                    print(f"  Creating missing model: {model_name}")
                    model_code = row.get('Model Code', f"{model_name[:3].upper()}-001")
                    cm = CarModel(
                        name=model_name,
                        model_code=model_code,
                        type=row.get('Type', 'SUV'),
                        identification_headers=id_heads,
                        production_headers=prod_heads,
                        material_headers=mat_heads
                    )
                    db.session.add(cm)
                    db.session.flush()

                # 2. Check SAP Part Number
                sap = row.get('SAP Part Number', '').strip()
                if not sap:
                    skipped_count += 1
                    continue
                
                # 3. Delete existing record if present (upsert behavior)
                existing = MasterData.query.filter_by(sap_part_number=sap).first()
                if existing:
                    db.session.delete(existing)
                    db.session.flush()
                
                # 4. Extract machine tonnage from Machine column
                machine = row.get('Machine', '').strip()
                tonnage_map = {"320T": "", "200T": "", "160T": "", "110T": "", "80T": "", "63T": ""}
                if machine in tonnage_map:
                    tonnage_map[machine] = "1"  # Mark this machine as used
                
                # 5. Build production data JSON
                p_data = {
                    "Strokes/Part": row.get('Strokes Per Part', '1'),
                    "320T": tonnage_map.get("320T", ""),
                    "200T": tonnage_map.get("200T", ""),
                    "160T": tonnage_map.get("160T", ""),
                    "110T": tonnage_map.get("110T", ""),
                    "80T": tonnage_map.get("80T", ""),
                    "63T": tonnage_map.get("63T", ""),
                    "Machine": machine,
                    "Part Wt.": row.get('Weight', '0.0'),
                    "Per Day Req": "500"
                }
                
                # 6. Build material data JSON
                m_data = {
                    "RM Thk mm": row.get('Material Thickness', ''),
                    "Sheet Width": row.get('Sheet Width', ''),
                    "Sheet Length": row.get('Sheet Length', ''),
                    "No of comp per sheet": "1",
                    "RM SIZE": f"{row.get('Sheet Width', '')} x {row.get('Sheet Length', '')}",
                    "RM Grade": row.get('Grade', ''),
                    "Act RM Sizes": f"{row.get('Sheet Width', '')} x {row.get('Sheet Length', '')}"
                }

                item = MasterData(
                    model=model_name,
                    part_number=row.get('Part Number', ''),
                    sap_part_number=sap,
                    description=row.get('Description', ''),
                    production_data=p_data,
                    material_data=m_data
                )
                db.session.add(item)
                imported_count += 1
                print(f"  [{imported_count}] {model_name} | {sap} | {row.get('Description', '')}")

            db.session.commit()
            print(f"\n{'='*60}")
            print(f"  Import Complete!")
            print(f"  ✓ Imported: {imported_count} parts")
            print(f"  ✗ Skipped:  {skipped_count} (missing SAP number)")
            print(f"{'='*60}")

if __name__ == "__main__":
    csv_file = os.path.join(os.path.dirname(os.path.dirname(__file__)), "master_combined.csv")
    if not os.path.exists(csv_file):
        # Fallback to absolute path
        csv_file = "/Users/dhagevidyasagar/Desktop/lps1/master_combined.csv"
    import_csv_data(csv_file)
