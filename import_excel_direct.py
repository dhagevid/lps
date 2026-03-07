import openpyxl
import os
from app_factory import create_app
from models import db, MasterData, CarModel

def import_excel_data(file_path):
    app = create_app()
    with app.app_context():
        if not os.path.exists(file_path):
            print(f"Error: File not found at {file_path}")
            return

        print(f"Importing data from {file_path}...")
        
        try:
            wb = openpyxl.load_workbook(file_path, data_only=True)
            ws = wb.active
            
            headers = []
            data_start_row = 1
            for idx, row in enumerate(ws.iter_rows(min_row=1, values_only=True), start=1):
                if row and row[0] and str(row[0]).strip().lower() == 'model':
                    headers = [cell for cell in row]
                    data_start_row = idx + 1
                    break
            
            if not headers:
                print("Could not find header row containing 'Model'")
                return
                
            rows = []
            
            for row in ws.iter_rows(min_row=data_start_row, values_only=True):
                # Stop if we hit empty rows
                if not any(row):
                    continue
                    
                row_dict = {}
                for i, h in enumerate(headers):
                    if h and i < len(row):
                        row_dict[str(h).strip()] = str(row[i] or '').strip()
                rows.append(row_dict)
            wb.close()
            
            if not rows:
                print("File contains no data rows")
                return

            id_heads = ["PART NUMBER", "SAP PART #", "DESCRIPTION"]
            prod_heads = ["Strokes/Part", "320T", "200T", "160T", "110T", "80T", "63T", "Machine", "Part Wt.", "Per Day Req"]
            mat_heads = ["RM Thk mm", "Sheet Width", "Sheet Length", "No of comp per sheet", "RM SIZE", "RM Grade", "Act RM Sizes"]
            
            imported = 0
            skipped = 0
            
            for row in rows:
                # Based on LPS G CHART headers we usually see
                model_name = row.get('Model', row.get('MODEL', '')).strip()
                sap = row.get('SAP Part Number', row.get('SAP CODE', '')).strip()
                desc = row.get('Description', row.get('PART NAME', '')).strip()
                part_no = row.get('Part Number', row.get('PART NO', '')).strip()
                
                if not model_name or not sap or sap.lower() in ['none', ''] or model_name.lower() in ['none', '']:
                    skipped += 1
                    continue
                
                cm = CarModel.query.filter_by(name=model_name).first()
                if not cm:
                    model_code = row.get('Model Code', f"{model_name.replace(' ', '-').upper()[:10]}-001")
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
                
                existing = MasterData.query.filter_by(sap_part_number=sap).first()
                if existing:
                    db.session.delete(existing)
                    db.session.flush()
                
                machine = row.get('Machine', row.get('M/C TONNAGE', '')).strip()
                tonnage_map = {"320T": "", "200T": "", "160T": "", "110T": "", "80T": "", "63T": ""}
                if machine in tonnage_map:
                    tonnage_map[machine] = "1"
                
                p_data = {
                    "Strokes/Part": row.get('Strokes Per Part', row.get('STROKES / PART', '1')),
                    "320T": tonnage_map.get("320T", ""),
                    "200T": tonnage_map.get("200T", ""),
                    "160T": tonnage_map.get("160T", ""),
                    "110T": tonnage_map.get("110T", ""),
                    "80T": tonnage_map.get("80T", ""),
                    "63T": tonnage_map.get("63T", ""),
                    "Machine": machine,
                    "Part Wt.": row.get('Weight', row.get('PART WT (Kg)', '0.0')),
                    "Per Day Req": row.get('Per Day Req', '500')
                }
                
                m_data = {
                    "RM Thk mm": row.get('Material Thickness', row.get('RM THICKNESS', '')),
                    "Sheet Width": row.get('Sheet Width', row.get('RM WIDTH', '')),
                    "Sheet Length": row.get('Sheet Length', row.get('RM LENGTH', '')),
                    "No of comp per sheet": row.get('No of comp per sheet', '1'),
                    "RM SIZE": f"{row.get('Sheet Width', '')} x {row.get('Sheet Length', '')}",
                    "RM Grade": row.get('Grade', row.get('RM GRADE', '')),
                    "Act RM Sizes": f"{row.get('Sheet Width', '')} x {row.get('Sheet Length', '')}"
                }
                
                item = MasterData(
                    model=model_name,
                    part_number=part_no,
                    sap_part_number=sap,
                    description=desc,
                    production_data=p_data,
                    material_data=m_data
                )
                db.session.add(item)
                imported += 1
                if imported % 100 == 0:
                    print(f"Imported {imported} items so far...")
            
            db.session.commit()
            print(f"Import complete! Imported: {imported}, Skipped: {skipped}")
            
        except Exception as e:
            db.session.rollback()
            print(f"Import failed: {e}")

if __name__ == "__main__":
    import sys
    if len(sys.argv) < 2:
        print("Usage: python import_excel_direct.py <path_to_excel_file>")
    else:
        import_excel_data(sys.argv[1])
