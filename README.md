# 3D DICOM Viewer

A web-based 3D medical imaging viewer built with Django and WebGL that allows uploading DICOM studies and visualizing them as 3D volumes with interactive controls.

### Prerequisites
- Python 3.8+
- pip
- Modern web browser with WebGL 2.0 support (Chrome, Firefox, Edge)

### Installation & Setup

1. **Clone the repository**
```bash
git clone <your-repo-url>
cd dicom-viewer
```

2. **Install dependencies**
```bash
pip install django pydicom numpy pillow
```

3. **Run migrations**
```bash
python manage.py makemigrations core
python manage.py migrate
```

4. **Start the development server**
```bash
python manage.py runserver
```

5. **Open in browser**
```
http://127.0.0.1:8000/
```

That's it! The application is now running.

---

##  Sample DICOM Data

### Option 1: Download Public CT Datasets

**Small CT Series (~10-20 slices):**
- DICOM Library: https://www.dicomlibrary.com/
- Search for "CT Chest" or "CT Abdomen"

**Cancer Imaging Archive (larger datasets):**
- URL: https://www.cancerimagingarchive.net/
- Download any CT series (100-300 slices recommended)

### Option 2: Generate Sample DICOM
```python
# Run this script to generate test DICOM files
generate_test_dicom_series()
  # Creates sample DICOM files in /tmp/test_dicom/
```

---

## 🏗️ Architecture & Design Decisions

### Backend (Django)
**Technology Stack:**
- **Django**: Web framework for API endpoints and file handling
- **pydicom**: DICOM file parsing and metadata extraction
- **NumPy**: Volume data processing and array manipulation

**Data Flow:**
1. User uploads DICOM files via multipart form
2. Django stores files and extracts metadata (PatientID, Study/Series UIDs, spatial info)
3. Files organized: Study → Series → Instances (hierarchical model)
4. Volume API endpoint stacks slices and returns Base64-encoded binary data

**Key Design Choices:**
- **FileField storage**: Simple and Django-native for file management
- **Prefetch related**: Optimized database queries using `prefetch_related()`
- **Base64 encoding**: Enables JSON transport of binary volume data
- **On-demand volume generation**: Volumes assembled when requested (tradeoff: latency vs storage)

### Frontend (WebGL + Three.js)
**Technology Stack:**
- **Three.js**: WebGL abstraction for 3D rendering
- **Custom GLSL shaders**: Direct Volume Rendering (DVR) implementation
- **OrbitControls**: Mouse interaction handling

**Rendering Pipeline:**
1. Fetch volume data + metadata (dimensions, spacing, origin)
2. Decode Base64 → TypedArray → normalize to [0,1]
3. Upload to GPU as 3D texture (Data3DTexture)
4. Ray marching shader:
   - Cast rays through volume
   - Sample 3D texture at each step
   - Apply transfer function (window/level)
   - Alpha compositing for opacity

**Key Design Choices:**
- **DVR over MPR**: More impressive visually, better for interview demo
- **BackSide rendering**: Standard approach - rays enter from back faces
- **Float32 texture**: Normalized HU values for GPU compatibility
- **Fixed step size**: 256 samples per ray (tradeoff: quality vs performance)

## Features Implemented

- **Upload & Ingest**: Multi-file DICOM upload with metadata extraction
- **Data API**: `/api/studies/`, `/api/series/<id>/`, `/api/series/<id>/volume/`
- **3D Rendering**: Direct Volume Rendering (DVR) with custom shaders
- **Interactions**: Rotate (left drag), Zoom (wheel), Pan (middle drag)
- **Window/Level**: Real-time sliders with CT presets (Lung, Soft Tissue, Bone)
- **Performance**: Handles 100-300 slice CT volumes smoothly

## Testing

### Run Backend Tests
```bash
python manage.py test core
```

**Tests included:**
- DICOM parsing validation
- Upload endpoint functionality
- API endpoint responses
- Volume data integrity

### Run Frontend Tests
```bash
# Open browser console on http://127.0.0.1:8000/
# Look for: "✅ Frontend sanity checks passed"
```

**Frontend checks:**
- Three.js library loading
- WebGL 2.0 availability
- 3D texture support
- Shader compilation

### Manual Testing Checklist
- [ ] Upload 4+ DICOM files successfully
- [ ] Series appears in sidebar
- [ ] Click series → 3D volume renders
- [ ] Mouse controls work (rotate/zoom/pan)
- [ ] Window/Level sliders update rendering
- [ ] Preset buttons change visualization
- [ ] No console errors during render

##  Project Structure

```
dicom-viewer/
├── core/                      # Django app
│   ├── models.py              # Study/Series/Instance models
│   ├── views.py               # API endpoints + upload logic
│   ├── urls.py                # URL routing
│   ├── tests.py               # Backend unit tests
│   ├── admin.py               # Django admin config
│   └── templates/
│       └── index.html         # Main viewer interface
├── media/dicom/               # Uploaded DICOM files (gitignored)
├── db.sqlite3                 # SQLite database (gitignored)
├── manage.py                  # Django CLI
├── README.md                  # This file
└── requirements.txt           # Python dependencies
```

## 🔧 Known Limitations & Future Work

### Current Limitations
1. **Single series view**: Can only view one series at a time (no multi-series comparison)
2. **No MPR**: Only DVR implemented (no axial/sagittal/coronal reslicing)
3. **Fixed transfer function**: Single opacity curve (no custom transfer function editor)
4. **No WASM**: DICOM decoding happens in Python (not in browser with WASM)
5. **No Web Workers**: Volume decoding blocks main thread (~1-2s)
6. **Memory intensive**: Full volume loaded to GPU (no tile-based streaming)
7. **No caching**: Volume regenerated on each request
8. **Limited error handling**: Assumes valid DICOM files

##  API Documentation

### `POST /upload/`
Upload DICOM files for processing.

**Request:**
- Content-Type: `multipart/form-data`
- Body: `dicom_files` (multiple files)

**Response:**
```json
{
  "success": true,
  "message": "Successfully uploaded 10 instances",
  "instances": 10
}
```

### `GET /api/studies/`
List all studies and series.

**Response:**
```json
[
  {
    "id": 1,
    "patient_id": "12345",
    "study_instance_uid": "1.2.840...",
    "series": [
      {
        "id": 1,
        "series_instance_uid": "1.2.840...",
        "instance_count": 120
      }
    ]
  }
]
```

### `GET /api/series/<series_id>/volume/`
Get 3D volume data for rendering.

**Response:**
```json
{
  "dimensions": [512, 512, 120],
  "spacing": [0.488281, 0.488281, 2.5],
  "origin": [-250.0, -250.0, 0.0],
  "direction": [1,0,0, 0,1,0, 0,0,1],
  "data_type": "int16",
  "volume_base64": "AAAAAQACAA..."
}
```