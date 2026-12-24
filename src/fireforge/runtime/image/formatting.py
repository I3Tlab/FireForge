import ismrmrd
import numpy as np

from fireforge.runtime.image.meta import bits_stored, output_meta


def as_volume(data, expected_shape):
    data = np.asarray(data)
    if np.iscomplexobj(data):
        data = np.abs(data)
    if not np.isfinite(data).all():
        raise ValueError("Reconstruction output contains NaN or infinite values")
    while data.ndim < 4:
        data = data[np.newaxis]
    if data.shape != expected_shape:
        raise ValueError(f"Image template output must keep the input shape {expected_shape}, "
                         f"got {data.shape}")
    return data


def to_int(data, max_value):
    peak = float(np.max(data)) if data.size else 0.0
    if peak > 0:
        data = data * (max_value / peak)
    return np.around(data).astype(np.int16)


def output_header(header, image):
    head = type(header).from_buffer_copy(header)
    head.data_type = image.data_type
    head.image_type = ismrmrd.IMTYPE_MAGNITUDE
    return head


def format_output_images(data, pipeline_inputs):
    headers = pipeline_inputs["image_headers"]
    metas = pipeline_inputs["image_meta"]
    max_value = 2 ** bits_stored(metas[0]) - 1

    volume = as_volume(data, pipeline_inputs["image"].shape)
    slices = to_int(volume, max_value).reshape(-1, *volume.shape[-2:])

    images = []
    z = 0
    for header, meta in zip(headers, metas):
        nz = max(1, int(header.matrix_size[2]))
        image = ismrmrd.Image.from_array(slices[z:z + nz], transpose=False)
        z += nz
        image.setHead(output_header(header, image))
        image.attribute_string = output_meta(meta, max_value).serialize()
        images.append(image)
    return images
