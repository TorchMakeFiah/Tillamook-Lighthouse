import os
import tkinter as tk
from tkinter import filedialog
from PIL import Image

def convert_jpg_to_png():
    # Initialize tkinter and hide the main blank root window
    root = tk.Tk()
    root.withdraw()

    # Open the file selection popup (allows selecting multiple files)
    file_paths = filedialog.askopenfilenames(
        title="Select JPG images to convert",
        filetypes=[("JPEG files", "*.jpg *.jpeg *.JPG *.JPEG")]
    )

    # Exit if the user cancels the popup
    if not file_paths:
        print("No files selected.")
        return

    for file_path in file_paths:
        try:
            # Open the JPG image
            with Image.open(file_path) as img:
                # Create the new file path with a .png extension
                base_name = os.path.splitext(file_path)[0]
                new_file_path = f"{base_name}.png"
                
                # Save as PNG
                img.save(new_file_path, "PNG")
                print(f"Converted: {os.path.basename(file_path)} -> {os.path.basename(new_file_path)}")
                
        except Exception as e:
            print(f"Failed to convert {file_path}: {e}")

    print("Done!")

if __name__ == "__main__":
    convert_jpg_to_png()
