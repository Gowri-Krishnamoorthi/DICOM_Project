"""
Utility to generate sample DICOM files for testing
Usage: python manage.py shell < generate_sample_dicom.py
"""

import pydicom
from pydicom.dataset import Dataset, FileDataset
import numpy as np
import os
from datetime import datetime


def generate_test_dicom_series(output_dir="/tmp/test_dicom", num_slices=10):
    """
    Generate a synthetic CT series for testing
    
    Args:
        output_dir: Directory to save DICOM files
        num_slices: Number of slices to generate
    """
    os.makedirs(output_dir, exist_ok=True)
    
    print(f"Generating {num_slices} test DICOM files in {output_dir}")
    
    # Common UIDs
    study_uid = "1.2.826.0.1.3680043.8.498.99999999999999999999"
    series_uid = "1.2.826.0.1.3680043.8.498.11111111111111111111"
    
    for slice_idx in range(num_slices):
        # Create file meta
        file_meta = pydicom.dataset.FileMetaDataset()
        file_meta.TransferSyntaxUID = pydicom.uid.ImplicitVRLittleEndian
        file_meta.MediaStorageSOPClassUID = '1.2.840.10008.5.1.4.1.1.2'  # CT Image Storage
        file_meta.MediaStorageSOPInstanceUID = f"{series_uid}.{slice_idx}"
        
        # Create dataset
        ds = FileDataset(
            f"slice_{slice_idx:03d}.dcm",
            {},
            file_meta=file_meta,
            preamble=b"\0" * 128
        )
        
        # Patient module
        ds.PatientName = "TEST^PATIENT"
        ds.PatientID = "TEST123"
        ds.PatientBirthDate = "19800101"
        ds.PatientSex = "O"
        
        # Study module
        ds.StudyInstanceUID = study_uid
        ds.StudyDate = datetime.now().strftime("%Y%m%d")
        ds.StudyTime = "120000"
        ds.StudyDescription = "Synthetic CT Chest"
        ds.StudyID = "1"
        
        # Series module
        ds.SeriesInstanceUID = series_uid
        ds.SeriesNumber = 1
        ds.SeriesDescription = "Test Series"
        ds.Modality = "CT"
        
        # Instance module
        ds.SOPClassUID = '1.2.840.10008.5.1.4.1.1.2'
        ds.SOPInstanceUID = file_meta.MediaStorageSOPInstanceUID
        ds.InstanceNumber = slice_idx + 1
        
        # Image module
        ds.Rows = 256
        ds.Columns = 256
        ds.BitsAllocated = 16
        ds.BitsStored = 16
        ds.HighBit = 15
        ds.PixelRepresentation = 1  # Signed
        ds.SamplesPerPixel = 1
        ds.PhotometricInterpretation = "MONOCHROME2"
        
        # Spatial metadata
        ds.PixelSpacing = [0.8, 0.8]  # 0.8mm per pixel
        ds.SliceThickness = 2.0  # 2mm slice thickness
        ds.ImagePositionPatient = [0.0, 0.0, slice_idx * 2.0]  # Z increases with slice
        ds.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]  # Standard axial
        ds.SliceLocation = slice_idx * 2.0
        
        # CT-specific
        ds.RescaleIntercept = -1024
        ds.RescaleSlope = 1
        ds.KVP = 120  # kVp
        
        # Generate synthetic pixel data
        # Create a simple pattern: darker edges, brighter center (simulates tissue)
        x = np.linspace(-1, 1, 256)
        y = np.linspace(-1, 1, 256)
        xx, yy = np.meshgrid(x, y)
        
        # Circular gradient (simulates body)
        radius = np.sqrt(xx**2 + yy**2)
        pixel_array = np.where(
            radius < 0.8,
            -500 + (1 - radius) * 600,  # Inside body: -500 to +100 HU
            -1000  # Outside: air
        ).astype(np.int16)
        
        # Add some noise for realism
        noise = np.random.normal(0, 20, (256, 256)).astype(np.int16)
        pixel_array = pixel_array + noise
        
        # Add a "spine" (high density line)
        if slice_idx >= 2 and slice_idx <= 7:
            pixel_array[120:136, 124:132] = 800  # Bone density
        
        ds.PixelData = pixel_array.tobytes()
        
        # Save file
        filename = os.path.join(output_dir, f"slice_{slice_idx:03d}.dcm")
        ds.save_as(filename, write_like_original=False)
        print(f"  Created: {filename}")
    
    print(f"\n✅ Generated {num_slices} DICOM files successfully!")
    print(f"📁 Location: {output_dir}")
    print(f"\n📋 To use these files:")
    print(f"   1. Open http://localhost:8000")
    print(f"   2. Click 'Choose Files'")
    print(f"   3. Select all files from: {output_dir}")
    print(f"   4. Click 'Upload & Process'")
    print(f"   5. Click the series to view in 3D\n")


if __name__ == "__main__":
    generate_test_dicom_series()