from app.services.file_validation_service import validate_file


files_to_test = [
    (
        "uploads/6f743085-5634-4325-a151-aa1e5c5bf493.pdf",
        "sample.pdf"
    ),
    (
        "uploads/test_company_policy.docx",
        "company_policy.docx"
    ),
    (
        "uploads/test_company_policy.txt",
        "company_policy.txt"
    )
]


for file_path, filename in files_to_test:

    print("\nTesting:", filename)

    try:
        result = validate_file(file_path, filename)

        print("VALIDATION SUCCESSFUL!")
        print(result)

    except Exception as error:
        print("VALIDATION FAILED!")
        print(error)