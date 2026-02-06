from django.db import models

class Study(models.Model):
    """DICOM Study - represents a complete imaging exam for a patient"""
    patient_id = models.CharField(max_length=100, blank=True, null=True, db_index=True)
    study_instance_uid = models.CharField(max_length=255, unique=True, db_index=True)
    study_date = models.DateField(blank=True, null=True)
    study_description = models.CharField(max_length=255, blank=True, null=True)
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name_plural = "Studies"
        ordering = ['-created_at']
    
    def __str__(self):
        return f"Study {self.patient_id or 'Unknown'} - {self.study_instance_uid[:16]}..."


class Series(models.Model):
    """DICOM Series - a collection of images within a study"""
    study = models.ForeignKey(Study, related_name="series", on_delete=models.CASCADE)
    series_instance_uid = models.CharField(max_length=255, db_index=True)
    series_number = models.IntegerField(default=0)
    series_description = models.CharField(max_length=255, blank=True, null=True)
    modality = models.CharField(max_length=16, blank=True, null=True)  # CT, MR, etc.
    
    # Spatial metadata (from first instance)
    pixel_spacing_x = models.FloatField(null=True, blank=True, help_text="mm per pixel in X")
    pixel_spacing_y = models.FloatField(null=True, blank=True, help_text="mm per pixel in Y")
    slice_thickness = models.FloatField(null=True, blank=True, help_text="mm between slices")
    image_orientation = models.JSONField(null=True, blank=True, help_text="ImageOrientationPatient")
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        verbose_name_plural = "Series"
        ordering = ['series_number']
        unique_together = ['study', 'series_instance_uid']
    
    def __str__(self):
        return f"Series {self.series_number} - {self.modality or 'Unknown'} ({self.instances.count()} slices)"


class Instance(models.Model):
    """DICOM Instance - a single image/slice"""
    series = models.ForeignKey(Series, related_name="instances", on_delete=models.CASCADE)
    sop_instance_uid = models.CharField(max_length=255, unique=True, db_index=True)
    instance_number = models.IntegerField(default=0, db_index=True)
    
    # File storage
    dicom_file = models.FileField(upload_to="dicom/")
    
    # Instance-specific spatial metadata
    image_position = models.JSONField(null=True, blank=True, help_text="ImagePositionPatient [x,y,z]")
    slice_location = models.FloatField(null=True, blank=True)
    
    # Rescale parameters for HU calculation
    rescale_intercept = models.FloatField(default=0.0)
    rescale_slope = models.FloatField(default=1.0)
    
    # Image dimensions
    rows = models.IntegerField(null=True, blank=True)
    columns = models.IntegerField(null=True, blank=True)
    
    created_at = models.DateTimeField(auto_now_add=True)
    
    class Meta:
        ordering = ['instance_number']
        unique_together = ['series', 'instance_number']
    
    def __str__(self):
        return f"Instance {self.instance_number} - {self.sop_instance_uid[:16]}..."