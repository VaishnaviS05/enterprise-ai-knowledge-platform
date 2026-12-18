import os
import pymupdf

from PIL import Image, ImageDraw, ImageFont

from app.services.pdf_ocr_service import (
    extract_text_from_scanned_pdf
)


# Step 1: Create a sample image containing text

image = Image.new(
    "RGB",
    (1200, 600),
    "white"
)

draw = ImageDraw.Draw(image)

font = ImageFont.truetype(
    "C:/Windows/Fonts/arial.ttf",
    38
)

sample_text = [
    "Enterprise AI Knowledge Management Platform",
    "",
    "Company Name: ABC Technologies",
    "Working Hours: 9 AM to 6 PM",
    "Annual Leave: 20 Days",
    "Sick Leave: 10 Days"
]

y_position = 60

for line in sample_text:

    draw.text(
        (50, y_position),
        line,
        fill="black",
        font=font
    )

    y_position += 75


# Step 2: Save image

image_path = "uploads/scanned_page.png"

image.save(image_path)


# Step 3: Create image-based PDF

pdf_path = "uploads/scanned_test.pdf"

pdf_document = pymupdf.open()

page = pdf_document.new_page(
    width=600,
    height=300
)

page.insert_image(
    page.rect,
    filename=image_path
)

pdf_document.save(pdf_path)

pdf_document.close()

print("Scanned PDF created successfully!")


# Step 4: Extract text using OCR

try:

    extracted_text = extract_text_from_scanned_pdf(
        pdf_path
    )

    print("\nSCANNED PDF OCR SUCCESSFUL!")

    print("\nExtracted Content:\n")

    print(extracted_text)

except Exception as error:

    print("\nOCR FAILED!")

    print(error)