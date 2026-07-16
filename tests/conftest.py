"""Shared pytest fixtures, including synthetic in-memory DICOM RT objects
(RTDOSE/RTSTRUCT/RTPLAN) built with pydicom so DICOM I/O tests don't depend
on external sample data."""

from __future__ import annotations

import io

import numpy as np
import pydicom
import pytest
from pydicom.dataset import Dataset, FileMetaDataset
from pydicom.uid import ExplicitVRLittleEndian, generate_uid


def _base_file_meta(sop_class_uid: str) -> FileMetaDataset:
    meta = FileMetaDataset()
    meta.MediaStorageSOPClassUID = sop_class_uid
    meta.MediaStorageSOPInstanceUID = generate_uid()
    meta.TransferSyntaxUID = ExplicitVRLittleEndian
    return meta


@pytest.fixture
def synthetic_rtdose_bytes() -> bytes:
    """A small 10x10x5 uniform-gradient dose grid, 1 Gy/slice-index in z,
    2 mm voxel spacing, centered at the origin."""
    nz, ny, nx = 5, 10, 10
    meta = _base_file_meta("1.2.840.10008.5.1.4.1.1.481.2")  # RT Dose Storage
    ds = Dataset()
    ds.file_meta = meta
    ds.is_little_endian = True
    ds.is_implicit_VR = False
    ds.Modality = "RTDOSE"
    ds.SOPClassUID = meta.MediaStorageSOPClassUID
    ds.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
    ds.PatientID = "TEST001"
    ds.PatientName = "Test^Phantom"
    ds.ImagePositionPatient = [-10.0, -10.0, 0.0]
    ds.PixelSpacing = [2.0, 2.0]  # [row spacing (dy), col spacing (dx)]
    ds.GridFrameOffsetVector = [0.0, 2.0, 4.0, 6.0, 8.0]
    ds.SliceThickness = 2.0
    ds.DoseUnits = "GY"
    ds.DoseGridScaling = 0.01
    ds.DoseType = "PHYSICAL"
    ds.SamplesPerPixel = 1
    ds.PhotometricInterpretation = "MONOCHROME2"
    ds.Rows = ny
    ds.Columns = nx
    ds.NumberOfFrames = nz
    ds.BitsAllocated = 16
    ds.BitsStored = 16
    ds.HighBit = 15
    ds.PixelRepresentation = 0

    # dose (cGy raw) increases by 500 (i.e. 5 Gy) per z-slice: slice k -> 5*k Gy after scaling*100
    raw = np.zeros((nz, ny, nx), dtype=np.uint16)
    for k in range(nz):
        raw[k, :, :] = int(500 * k)  # * scaling(0.01) = 5*k Gy uniform per slice
    ds.PixelData = raw.tobytes()

    buf = io.BytesIO()
    ds.save_as(buf, enforce_file_format=True)
    buf.seek(0)
    return buf.getvalue()


@pytest.fixture
def synthetic_rtstruct_bytes() -> bytes:
    """A single square ROI 'PTV' spanning x,y in [-4,4] mm on every z slice
    (0,2,4,6,8), matching the synthetic dose grid fixture."""
    meta = _base_file_meta("1.2.840.10008.5.1.4.1.1.481.3")  # RT Structure Set Storage
    ds = Dataset()
    ds.file_meta = meta
    ds.is_little_endian = True
    ds.is_implicit_VR = False

    ds.Modality = "RTSTRUCT"
    ds.SOPClassUID = meta.MediaStorageSOPClassUID
    ds.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
    ds.PatientID = "TEST001"
    ds.PatientName = "Test^Phantom"

    roi_seq_item = Dataset()
    roi_seq_item.ROINumber = 1
    roi_seq_item.ROIName = "PTV"
    roi_seq_item.ReferencedFrameOfReferenceUID = generate_uid()
    ds.StructureSetROISequence = [roi_seq_item]

    square = [-4, -4, -4, 4, 4, 4, 4, -4]  # x1,y1,x2,y2,x3,y3,x4,y4 (closed by 4 pts)

    roi_contour = Dataset()
    roi_contour.ReferencedROINumber = 1
    roi_contour.ROIDisplayColor = [255, 0, 0]
    contour_seq = []
    for z in (0.0, 2.0, 4.0, 6.0, 8.0):
        c = Dataset()
        c.ContourGeometricType = "CLOSED_PLANAR"
        pts = []
        for i in range(0, len(square), 2):
            pts += [square[i], square[i + 1], z]
        c.ContourData = pts
        c.NumberOfContourPoints = len(pts) // 3
        contour_seq.append(c)
    roi_contour.ContourSequence = contour_seq
    ds.ROIContourSequence = [roi_contour]

    rt_roi_obs = Dataset()
    rt_roi_obs.ObservationNumber = 1
    rt_roi_obs.ReferencedROINumber = 1
    rt_roi_obs.RTROIInterpretedType = "PTV"
    ds.RTROIObservationsSequence = [rt_roi_obs]

    buf = io.BytesIO()
    ds.save_as(buf, enforce_file_format=True)
    buf.seek(0)
    return buf.getvalue()


@pytest.fixture
def synthetic_rtplan_bytes() -> bytes:
    meta = _base_file_meta("1.2.840.10008.5.1.4.1.1.481.5")  # RT Plan Storage
    ds = Dataset()
    ds.file_meta = meta
    ds.is_little_endian = True
    ds.is_implicit_VR = False

    ds.Modality = "RTPLAN"
    ds.SOPClassUID = meta.MediaStorageSOPClassUID
    ds.SOPInstanceUID = meta.MediaStorageSOPInstanceUID
    ds.PatientID = "TEST001"
    ds.PatientName = "Test^Phantom"
    ds.RTPlanLabel = "TestPlan"

    fg = Dataset()
    fg.FractionGroupNumber = 1
    fg.NumberOfFractionsPlanned = 25
    ds.FractionGroupSequence = [fg]

    dose_ref = Dataset()
    dose_ref.DoseReferenceNumber = 1
    dose_ref.DoseReferenceStructureType = "SITE"
    dose_ref.TargetPrescriptionDose = 50.0
    ds.DoseReferenceSequence = [dose_ref]

    beam = Dataset()
    beam.BeamNumber = 1
    beam.BeamName = "Beam1"
    ds.BeamSequence = [beam]

    buf = io.BytesIO()
    ds.save_as(buf, enforce_file_format=True)
    buf.seek(0)
    return buf.getvalue()
