from django.contrib import admin
from .models import Study, Series, Instance


@admin.register(Study)
class StudyAdmin(admin.ModelAdmin):
    list_display = ('patient_id', 'study_instance_uid_short', 'study_date', 'series_count', 'created_at')
    list_filter = ('study_date', 'created_at')
    search_fields = ('patient_id', 'study_instance_uid', 'study_description')
    readonly_fields = ('created_at',)
    
    def study_instance_uid_short(self, obj):
        """Show shortened UID"""
        return obj.study_instance_uid[:30] + "..." if len(obj.study_instance_uid) > 30 else obj.study_instance_uid
    study_instance_uid_short.short_description = 'Study UID'
    
    def series_count(self, obj):
        """Count series in this study"""
        return obj.series.count()
    series_count.short_description = 'Series'


@admin.register(Series)
class SeriesAdmin(admin.ModelAdmin):
    list_display = ('series_number', 'modality', 'series_description', 'instance_count', 'study_patient_id', 'created_at')
    list_filter = ('modality', 'created_at')
    search_fields = ('series_instance_uid', 'series_description', 'study__patient_id')
    readonly_fields = ('created_at',)
    
    def instance_count(self, obj):
        """Count instances in this series"""
        return obj.instances.count()
    instance_count.short_description = 'Slices'
    
    def study_patient_id(self, obj):
        """Show patient ID from related study"""
        return obj.study.patient_id
    study_patient_id.short_description = 'Patient'


@admin.register(Instance)
class InstanceAdmin(admin.ModelAdmin):
    list_display = ('instance_number', 'sop_instance_uid_short', 'series_info', 'dimensions', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('sop_instance_uid', 'series__series_instance_uid')
    readonly_fields = ('created_at',)
    
    def sop_instance_uid_short(self, obj):
        """Show shortened SOP UID"""
        return obj.sop_instance_uid[:30] + "..." if len(obj.sop_instance_uid) > 30 else obj.sop_instance_uid
    sop_instance_uid_short.short_description = 'SOP UID'
    
    def series_info(self, obj):
        """Show series details"""
        return f"Series {obj.series.series_number} ({obj.series.modality})"
    series_info.short_description = 'Series'
    
    def dimensions(self, obj):
        """Show image dimensions"""
        if obj.rows and obj.columns:
            return f"{obj.columns}×{obj.rows}"
        return "N/A"
    dimensions.short_description = 'Size'