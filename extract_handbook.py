import pypdf

path = r"E:\SteamLibrary\steamapps\common\Assetto Corsa Competizione Dedicated Server\server\ServerAdminHandbook.pdf"
r = pypdf.PdfReader(path)
with open("handbook_text.txt", "w", encoding="utf-8") as f:
    for i, p in enumerate(r.pages):
        f.write(f"\n===== PAGE {i+1} =====\n")
        f.write(p.extract_text() or "")
print("extracted", len(r.pages), "pages")