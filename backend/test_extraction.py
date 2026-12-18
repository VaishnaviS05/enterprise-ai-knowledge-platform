from app.services.extraction_service import extract_text_from_pdf

file_path = "uploads/6f743085-5634-4325-a151-aa1e5c5bf493.pdf"

try:
    text = extract_text_from_pdf(file_path)

    if text:
        print("\nPDF TEXT EXTRACTED SUCCESSFULLY!")
        print("\nExtracted Content:\n")
        print(text)
    else:
        print("\nNo readable text found in PDF.")

except Exception as error:
    print("\nError:", error)