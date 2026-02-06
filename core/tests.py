import base64
from django.test import TestCase, Client
from django.core.files.uploadedfile import SimpleUploadedFile
from core.models import Study, Series, Instance
import pydicom
from pydicom.dataset import Dataset, FileDataset
from io import BytesIO
import numpy as np
from datetime import datetime
import tempfile
import os


class DICOMModelTest(TestCase):
    """Test DICOM data models"""
    
    def setUp(self):
        """Create test study and series"""
        self.study = Study.objects.create(
            patient_id="TEST001",
            study_instance_uid="1.2.3.4.5.6.7.8.9.0",
            study_description="Test CT Scan"
        )
        
        self.series = Series.objects.create(
            study=self.study,
            series_instance_uid="1.2.3.4.5.6.7.8.9.1",
            series_number=1,
            modality="CT",
            pixel_spacing_x=0.5,
            pixel_spacing_y=0.5,
            slice_thickness=2.5
        )
    
    def test_study_creation(self):
        """Test Study model creation"""
        self.assertEqual(self.study.patient_id, "TEST001")
        self.assertEqual(self.study.series.count(), 1)
    
    def test_series_relationship(self):
        """Test Study-Series foreign key relationship"""
        series = self.study.series.first()
        self.assertEqual(series.series_instance_uid, "1.2.3.4.5.6.7.8.9.1")
        self.assertEqual(series.modality, "CT")
    
    def test_instance_creation(self):
        """Test Instance model creation"""
        instance = Instance.objects.create(
            series=self.series,
            sop_instance_uid="1.2.3.4.5.6.7.8.9.2",
            instance_number=1,
            rows=512,
            columns=512,
            rescale_intercept=-1024.0,
            rescale_slope=1.0
        )
        
        self.assertEqual(instance.instance_number, 1)
        self.assertEqual(instance.series, self.series)
        self.assertEqual(self.series.instances.count(), 1)


class DICOMParsingTest(TestCase):
    """Test DICOM file parsing"""
    
    def create_minimal_dicom(self):
        """Create a minimal valid DICOM file for testing"""
        file_meta = pydicom.dataset.FileMetaDataset()
        file_meta.TransferSyntaxUID = pydicom.uid.ImplicitVRLittleEndian
        file_meta.MediaStorageSOPClassUID = '1.2.840.10008.5.1.4.1.1.2'  # CT Image Storage
        file_meta.MediaStorageSOPInstanceUID = '1.2.3.4.5.6.7.8.9.10'
        
        ds = FileDataset("test", {}, file_meta=file_meta, preamble=b"\0" * 128)
        
        # Required DICOM tags
        ds.PatientID = "TEST123"
        ds.StudyInstanceUID = "1.2.3.4.5"
        ds.SeriesInstanceUID = "1.2.3.4.5.1"
        ds.SOPInstanceUID = "1.2.3.4.5.1.1"
        ds.SOPClassUID = '1.2.840.10008.5.1.4.1.1.2'
        ds.Modality = "CT"
        ds.InstanceNumber = 1
        ds.Rows = 64
        ds.Columns = 64
        ds.PixelSpacing = [1.0, 1.0]
        ds.SliceThickness = 2.5
        ds.ImagePositionPatient = [0.0, 0.0, 0.0]
        ds.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]
        ds.RescaleIntercept = -1024
        ds.RescaleSlope = 1
        ds.BitsAllocated = 16
        ds.BitsStored = 16
        ds.HighBit = 15
        ds.PixelRepresentation = 1
        ds.SamplesPerPixel = 1
        ds.PhotometricInterpretation = "MONOCHROME2"
        
        # Create pixel data (64x64 array)
        pixel_array = np.random.randint(-1000, 1000, (64, 64), dtype=np.int16)
        ds.PixelData = pixel_array.tobytes()
        
        # Write to BytesIO
        bio = BytesIO()
        ds.save_as(bio, write_like_original=False)
        bio.seek(0)
        
        return bio
    
    def test_dicom_reading(self):
        """Test basic DICOM file reading"""
        bio = self.create_minimal_dicom()
        ds = pydicom.dcmread(bio, force=True)
        
        self.assertEqual(ds.PatientID, "TEST123")
        self.assertEqual(ds.Modality, "CT")
        self.assertEqual(ds.Rows, 64)
        self.assertEqual(ds.Columns, 64)
        self.assertEqual(ds.RescaleIntercept, -1024)
        self.assertEqual(ds.RescaleSlope, 1)
    
    def test_metadata_extraction(self):
        """Test extraction of spatial metadata"""
        bio = self.create_minimal_dicom()
        ds = pydicom.dcmread(bio, force=True)
        
        pixel_spacing = [float(v) for v in ds.PixelSpacing]
        self.assertEqual(pixel_spacing, [1.0, 1.0])
        
        image_position = [float(v) for v in ds.ImagePositionPatient]
        self.assertEqual(image_position, [0.0, 0.0, 0.0])
        
        self.assertEqual(float(ds.SliceThickness), 2.5)


class APIEndpointTest(TestCase):
    """Test REST API endpoints"""
    
    def setUp(self):
        """Set up test data"""
        self.client = Client()
        
        # Create test study with series
        self.study = Study.objects.create(
            patient_id="API_TEST",
            study_instance_uid="1.2.3.999"
        )
        
        self.series = Series.objects.create(
            study=self.study,
            series_instance_uid="1.2.3.999.1",
            series_number=1,
            modality="CT"
        )
    
    def test_list_studies_endpoint(self):
        """Test /api/studies/ returns study list"""
        response = self.client.get('/api/studies/')
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        self.assertIsInstance(data, list)
        self.assertEqual(len(data), 1)
        self.assertEqual(data[0]['patient_id'], "API_TEST")
    
    def test_get_series_not_found(self):
        """Test /api/series/<id>/ with invalid ID"""
        response = self.client.get('/api/series/99999/')
        
        self.assertEqual(response.status_code, 404)
        self.assertIn('error', response.json())
    
    def test_get_volume_no_instances(self):
        """Test /api/series/<id>/volume/ with empty series"""
        response = self.client.get(f'/api/series/{self.series.id}/volume/')
        
        self.assertEqual(response.status_code, 400)
        self.assertIn('error', response.json())


class UploadViewTest(TestCase):
    """Test DICOM upload functionality"""
    
    def create_test_dicom_file(self):
        """Create a minimal DICOM file for upload testing"""
        file_meta = pydicom.dataset.FileMetaDataset()
        file_meta.TransferSyntaxUID = pydicom.uid.ImplicitVRLittleEndian
        file_meta.MediaStorageSOPClassUID = '1.2.840.10008.5.1.4.1.1.2'
        file_meta.MediaStorageSOPInstanceUID = '1.2.3.upload.test'
        
        ds = FileDataset("upload_test", {}, file_meta=file_meta, preamble=b"\0" * 128)
        
        ds.PatientID = "UPLOAD001"
        ds.StudyInstanceUID = "1.2.3.upload"
        ds.SeriesInstanceUID = "1.2.3.upload.s1"
        ds.SOPInstanceUID = "1.2.3.upload.test"
        ds.SOPClassUID = '1.2.840.10008.5.1.4.1.1.2'
        ds.Modality = "CT"
        ds.InstanceNumber = 1
        ds.Rows = 32
        ds.Columns = 32
        ds.PixelSpacing = [1.0, 1.0]
        ds.ImagePositionPatient = [0, 0, 0]
        ds.ImageOrientationPatient = [1, 0, 0, 0, 1, 0]
        ds.RescaleIntercept = 0
        ds.RescaleSlope = 1
        ds.BitsAllocated = 16
        ds.BitsStored = 16
        ds.HighBit = 15
        ds.PixelRepresentation = 0
        ds.SamplesPerPixel = 1
        ds.PhotometricInterpretation = "MONOCHROME2"
        ds.PixelData = np.zeros((32, 32), dtype=np.uint16).tobytes()
        
        bio = BytesIO()
        ds.save_as(bio, write_like_original=False)
        bio.seek(0)
        
        return bio
    
    def test_upload_dicom_success(self):
        """Test successful DICOM file upload"""
        dicom_data = self.create_test_dicom_file()
        
        uploaded_file = SimpleUploadedFile(
            "test.dcm",
            dicom_data.read(),
            content_type="application/dicom"
        )
        
        response = self.client.post('/upload/', {
            'dicom_files': [uploaded_file]
        })
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        self.assertTrue(data['success'])
        self.assertEqual(data['instances'], 1)
        
        # Verify database entries
        self.assertEqual(Study.objects.count(), 1)
        self.assertEqual(Series.objects.count(), 1)
        self.assertEqual(Instance.objects.count(), 1)
        
        study = Study.objects.first()
        self.assertEqual(study.patient_id, "UPLOAD001")
    
    def test_upload_no_files(self):
        """Test upload endpoint with no files"""
        response = self.client.post('/upload/', {})
        
        self.assertEqual(response.status_code, 200)
        data = response.json()
        
        self.assertFalse(data['success'])
        self.assertIn('No files', data['message'])


class VolumeGenerationTest(TestCase):
    """Test 3D volume generation logic"""
    
    def test_numpy_stacking(self):
        """Test volume array stacking"""
        # Create 4 slices of 16x16 pixels
        slices = [np.random.randint(-1000, 1000, (16, 16), dtype=np.int16) for _ in range(4)]
        
        volume = np.stack(slices, axis=0)
        
        self.assertEqual(volume.shape, (4, 16, 16))
        self.assertEqual(volume.dtype, np.int16)
    
    def test_base64_encoding(self):
        """Test Base64 encoding of volume data"""
        volume = np.zeros((2, 4, 4), dtype=np.int16)
        volume_bytes = volume.tobytes()
        base64_str = base64.b64encode(volume_bytes).decode('utf-8')
        
        # Verify can decode back
        decoded_bytes = base64.b64decode(base64_str)
        decoded_volume = np.frombuffer(decoded_bytes, dtype=np.int16).reshape((2, 4, 4))
        
        np.testing.assert_array_equal(volume, decoded_volume)


