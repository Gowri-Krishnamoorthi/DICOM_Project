import pydicom
from django.shortcuts import redirect, render
from django.http import JsonResponse
from .models import Study, Series, Instance
from django.core.files.base import ContentFile
import base64
import numpy as np
from datetime import datetime

def index(request):
    """Render main viewer page"""
    return render(request, "index.html")


def upload_dicom(request):
    """Upload DICOM files and parse metadata"""
    if request.method == "POST":
        files = request.FILES.getlist("dicom_files")
        
        if not files:
            return JsonResponse({"success": False, "message": "No files uploaded"})

        instances_created = 0
        errors = []

        for f in files:
            try:
                # Read DICOM metadata
                ds = pydicom.dcmread(f, force=True)

                # Extract Study-level metadata
                study_uid = str(ds.get("StudyInstanceUID", "NO_STUDY"))
                patient_id = str(ds.get("PatientID", "Unknown"))
                study_date_raw = ds.get("StudyDate", None)
                study_description = str(ds.get("StudyDescription", ""))
                
                # Parse study date if available
                study_date = None
                if study_date_raw:
                    try:
                        study_date = datetime.strptime(str(study_date_raw), "%Y%m%d").date()
                    except:
                        pass

                # Get or create Study
                study, _ = Study.objects.get_or_create(
                    study_instance_uid=study_uid,
                    defaults={
                        "patient_id": patient_id,
                        "study_date": study_date,
                        "study_description": study_description
                    }
                )

                # Extract Series-level metadata
                series_uid = str(ds.get("SeriesInstanceUID", "NO_SERIES"))
                series_number = int(ds.get("SeriesNumber", 0))
                series_description = str(ds.get("SeriesDescription", ""))
                modality = str(ds.get("Modality", ""))
                
                # Extract spatial metadata (from first instance)
                pixel_spacing = ds.get("PixelSpacing", None)
                pixel_spacing_x = float(pixel_spacing[0]) if pixel_spacing else None
                pixel_spacing_y = float(pixel_spacing[1]) if pixel_spacing else None
                slice_thickness = float(ds.get("SliceThickness", 0)) if "SliceThickness" in ds else None
                
                image_orientation = None
                if "ImageOrientationPatient" in ds:
                    image_orientation = [float(v) for v in ds.ImageOrientationPatient]

                # Get or create Series (update metadata if already exists)
                series, created = Series.objects.get_or_create(
                    study=study,
                    series_instance_uid=series_uid,
                    defaults={
                        "series_number": series_number,
                        "series_description": series_description,
                        "modality": modality,
                        "pixel_spacing_x": pixel_spacing_x,
                        "pixel_spacing_y": pixel_spacing_y,
                        "slice_thickness": slice_thickness,
                        "image_orientation": image_orientation
                    }
                )
                
                # Update series metadata if this is not the first instance
                if not created and series.pixel_spacing_x is None:
                    if pixel_spacing_x:
                        series.pixel_spacing_x = pixel_spacing_x
                        series.pixel_spacing_y = pixel_spacing_y
                        series.slice_thickness = slice_thickness
                        series.image_orientation = image_orientation
                        series.save()

                # Extract Instance-level metadata
                sop_uid = str(ds.get("SOPInstanceUID", "NO_SOP"))
                instance_number = int(ds.get("InstanceNumber", 0))
                
                image_position = None
                if "ImagePositionPatient" in ds:
                    image_position = [float(v) for v in ds.ImagePositionPatient]
                
                slice_location = float(ds.get("SliceLocation", 0)) if "SliceLocation" in ds else None
                rescale_intercept = float(ds.get("RescaleIntercept", 0))
                rescale_slope = float(ds.get("RescaleSlope", 1))
                rows = int(ds.Rows) if "Rows" in ds else None
                columns = int(ds.Columns) if "Columns" in ds else None

                # Reset file pointer before saving
                f.seek(0)

                # Create Instance
                instance = Instance(
                    series=series,
                    sop_instance_uid=sop_uid,
                    instance_number=instance_number,
                    image_position=image_position,
                    slice_location=slice_location,
                    rescale_intercept=rescale_intercept,
                    rescale_slope=rescale_slope,
                    rows=rows,
                    columns=columns
                )

                # Save file with proper name
                original_name = f.name
                if not original_name.lower().endswith(".dcm"):
                    original_name += ".dcm"

                instance.dicom_file.save(original_name, ContentFile(f.read()), save=True)
                instances_created += 1

            except Exception as e:
                error_msg = f"Error processing {f.name}: {str(e)}"
                print(error_msg)
                errors.append(error_msg)
                continue

        response_data = {
            "success": True,
            "message": f"Successfully uploaded {instances_created} instances",
            "instances": instances_created
        }
        
        if errors:
            response_data["warnings"] = errors[:5]  # Limit to first 5 errors
        
        return JsonResponse(response_data)

    return redirect("/")


def list_studies(request):
    """List all studies and their series"""
    studies_data = []

    for study in Study.objects.all().prefetch_related('series__instances'):
        series_list = []
        
        for s in study.series.all():
            series_list.append({
                "id": s.id,
                "series_instance_uid": s.series_instance_uid,
                "series_number": s.series_number,
                "series_description": s.series_description,
                "modality": s.modality,
                "instance_count": s.instances.count()
            })

        studies_data.append({
            "id": study.id,
            "patient_id": study.patient_id,
            "study_instance_uid": study.study_instance_uid,
            "study_date": study.study_date.isoformat() if study.study_date else None,
            "study_description": study.study_description,
            "series": series_list
        })

    return JsonResponse(studies_data, safe=False)


def get_series(request, series_id):
    """Get all instances for a series with full URLs"""
    try:
        series = Series.objects.get(id=series_id)
    except Series.DoesNotExist:
        return JsonResponse({"error": "Series not found"}, status=404)

    # Order by instance number for proper stack display
    instances = series.instances.all().order_by("instance_number")

    # Build absolute URLs
    image_urls = [
        request.build_absolute_uri(instance.dicom_file.url)
        for instance in instances
    ]

    return JsonResponse({
        "series_id": series.id,
        "series_instance_uid": series.series_instance_uid,
        "instances": image_urls,
        "count": len(image_urls)
    })


def get_volume(request, series_id):
    """Get stacked volume data for 3D rendering"""
    try:
        series = Series.objects.get(id=series_id)
    except Series.DoesNotExist:
        return JsonResponse({"error": "Series not found"}, status=404)

    instances = series.instances.all().order_by("instance_number")

    if not instances:
        return JsonResponse({"error": "No instances in series"}, status=400)

    try:
        # Load all DICOM files
        dss = [pydicom.dcmread(instance.dicom_file.path) for instance in instances]

        ds0 = dss[0]
        ds_last = dss[-1] if len(dss) > 1 else ds0

        rows = int(ds0.Rows)
        columns = int(ds0.Columns)
        num_slices = len(instances)

        # Get pixel spacing from database or DICOM
        if series.pixel_spacing_x and series.pixel_spacing_y:
            pixel_spacing = [series.pixel_spacing_x, series.pixel_spacing_y]
        else:
            pixel_spacing = [float(v) for v in ds0.PixelSpacing] if 'PixelSpacing' in ds0 else [1.0, 1.0]
        
        # Compute slice spacing
        if num_slices > 1 and 'ImagePositionPatient' in ds0 and 'ImagePositionPatient' in ds_last:
            pos0 = np.array([float(v) for v in ds0.ImagePositionPatient])
            pos_last = np.array([float(v) for v in ds_last.ImagePositionPatient])
            z_diff = np.linalg.norm(pos_last - pos0)
            z_spacing = z_diff / (num_slices - 1)
        elif series.slice_thickness:
            z_spacing = series.slice_thickness
        else:
            z_spacing = pixel_spacing[0]  # fallback

        spacing = [pixel_spacing[0], pixel_spacing[1], z_spacing]

        # Get origin
        origin = [float(v) for v in ds0.ImagePositionPatient] if 'ImagePositionPatient' in ds0 else [0.0, 0.0, 0.0]

        # Get direction matrix
        if 'ImageOrientationPatient' in ds0:
            iop = [float(v) for v in ds0.ImageOrientationPatient]
            row_cos = iop[0:3]
            col_cos = iop[3:6]
            normal = np.cross(row_cos, col_cos).tolist()
            direction = row_cos + col_cos + normal
        else:
            direction = [1,0,0, 0,1,0, 0,0,1]  # identity

        # Get rescale parameters
        intercept = float(ds0.get('RescaleIntercept', 0))
        slope = float(ds0.get('RescaleSlope', 1))

        # Stack pixels and apply rescale to get HU
        pixel_arrays = [ds.pixel_array * slope + intercept for ds in dss]
        volume_array = np.stack(pixel_arrays, axis=0).astype(np.int16)

        # Encode volume as Base64
        volume_bytes = volume_array.tobytes()
        base64_bytes = base64.b64encode(volume_bytes).decode('utf-8')

        return JsonResponse({
            'dimensions': [columns, rows, num_slices],
            'spacing': spacing,
            'origin': origin,
            'direction': direction,
            'data_type': 'int16',
            'volume_base64': base64_bytes,
            'metadata': {
                'modality': series.modality,
                'series_description': series.series_description,
                'patient_id': series.study.patient_id
            }
        })
        
    except Exception as e:
        return JsonResponse({
            "error": f"Failed to generate volume: {str(e)}"
        }, status=500)