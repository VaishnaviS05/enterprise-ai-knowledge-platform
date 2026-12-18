from docx import Document

from app.services.docx_extraction_service import (
    extract_text_from_docx
)

# Create a sample Word document
doc = Document()

doc.add_heading(
    "Enterprise AI Knowledge Management Platform",
    level=1
)

doc.add_paragraph(
    "This is a sample company policy document."
)

doc.add_paragraph(
    "Working Hours: 9 AM to 6 PM."
)

doc.add_paragraph(
    "Annual Leave: 20 Days."
)

# Add a table
table = doc.add_table(rows=1, cols=2)

table.rows[0].cells[0].text = "Policy"
table.rows[0].cells[1].text = "Details"

row = table.add_row()

row.cells[0].text = "Sick Leave"
row.cells[1].text = "10 Days"

# Save the document
file_path = "uploads/test_company_policy.docx"

doc.save(file_path)

print("Sample DOCX created successfully!")

# Extract text
try:

    text = extract_text_from_docx(file_path)

    if text:
        print("\nDOCX TEXT EXTRACTED SUCCESSFULLY!")
        print("\nExtracted Content:\n")
        print(text)

    else:
        print("\nNo readable text found.")

except Exception as error:

    print("\nError:", error)