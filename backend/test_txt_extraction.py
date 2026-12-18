from app.services.txt_extraction_service import extract_text_from_txt

# Create sample TXT file
file_path = "uploads/test_company_policy.txt"

sample_content = """
Enterprise AI Knowledge Management Platform

Company Working Hours: 9 AM to 6 PM.

Annual Leave: 20 Days.

Sick Leave: 10 Days.

Work From Home: 2 Days per week.
"""

# Save sample content
with open(file_path, "w", encoding="utf-8") as file:
    file.write(sample_content)

print("Sample TXT file created successfully!")

# Extract text
try:
    text = extract_text_from_txt(file_path)

    if text:
        print("\nTXT TEXT EXTRACTED SUCCESSFULLY!")
        print("\nExtracted Content:\n")
        print(text)

    else:
        print("\nNo readable text found.")

except Exception as error:
    print("\nError:", error)