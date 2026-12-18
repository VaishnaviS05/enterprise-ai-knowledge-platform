from PIL import Image, ImageDraw, ImageFont

from app.services.ocr_service import extract_text_from_image


# Step 1: Create sample image
image = Image.new(
    "RGB",
    (900, 400),
    color="white"
)

draw = ImageDraw.Draw(image)

# Step 2: Load font
font = ImageFont.truetype(
    "C:/Windows/Fonts/arial.ttf",
    32
)

# Step 3: Add text to image
sample_text = [
    "Enterprise AI Knowledge Management Platform",
    "",
    "Company Name: ABC Technologies",
    "Working Hours: 9 AM to 6 PM",
    "Annual Leave: 20 Days",
    "Sick Leave: 10 Days"
]

y_position = 40

for line in sample_text:

    draw.text(
        (40, y_position),
        line,
        fill="black",
        font=font
    )

    y_position += 55


# Step 4: Save sample image
image.save("uploads/ocr_test.png")

print("Sample image created successfully!")


# Step 5: Extract text using OCR
try:

    extracted_text = extract_text_from_image(
        "uploads/ocr_test.png"
    )

    print("\nOCR EXTRACTION SUCCESSFUL!")

    print("\nExtracted Content:\n")

    print(extracted_text)

except Exception as error:

    print("\nOCR EXTRACTION FAILED!")

    print(error)