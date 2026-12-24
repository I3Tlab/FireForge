import base64

import ismrmrd
import numpy as np
import pytest

from fireforge.runtime.image import assembly, classification, formatting, meta


pytestmark = pytest.mark.integration


def image(value=1, z=0, contrast=0, series=1, kind=ismrmrd.IMTYPE_MAGNITUDE):
    result = ismrmrd.Image.from_array(np.full((6, 8), value, dtype=np.int16), transpose=False)
    result.image_type = kind
    result.contrast = contrast
    result.image_series_index = series
    result.slice = z
    result.position = (0, 0, float(z))
    result.slice_dir = (0, 0, 1)
    result.attribute_string = ismrmrd.Meta({"Custom": "preserved"}).serialize()
    return result


def test_classify_images_groups_series_and_type_and_stops_at_sentinel(caplog):
    a, b, c = image(series=1), image(series=2), image(series=1, kind=ismrmrd.IMTYPE_PHASE)
    with caplog.at_level("WARNING"):
        groups = classification.classify_images([a, object(), b, c, None, image(series=3)])
    assert groups == {(1, ismrmrd.IMTYPE_MAGNITUDE): [a], (2, ismrmrd.IMTYPE_MAGNITUDE): [b],
                      (1, ismrmrd.IMTYPE_PHASE): [c]}
    assert "skipped 1 items" in caplog.text


def test_image_assembly_sorts_contrasts_and_physical_positions(mrd_header):
    items = [image(4, z=1, contrast=1), image(2, z=1), image(3, z=0, contrast=1), image(1, z=0)]
    result = assembly.assemble_image_inputs(items, mrd_header())
    assert result["image"].shape == (2, 2, 6, 8)
    assert result["image"].dtype == np.float32
    np.testing.assert_array_equal(result["image"][:, :, 0, 0], [[1, 2], [3, 4]])
    assert len(result["image_headers"]) == 4
    assert all(item["Custom"] == "preserved" for item in result["image_meta"])


@pytest.mark.parametrize("field", ["average", "phase", "repetition", "set"])
def test_image_assembly_rejects_mixed_measurement_counters(field):
    first, second = image(), image(z=1)
    setattr(second, field, 1)
    with pytest.raises(ValueError, match=f"one {field}"):
        assembly.check_supported([first, second])


def test_image_order_requires_equal_slice_counts_for_contrasts():
    with pytest.raises(ValueError, match="different numbers"):
        assembly.order_images([image(), image(z=1), image(contrast=1)])


def test_phase_images_are_converted_to_radians(mrd_header):
    items = [image(0, z=0, kind=ismrmrd.IMTYPE_PHASE), image(2048, z=1, kind=ismrmrd.IMTYPE_PHASE)]
    result = assembly.assemble_image_inputs(items, mrd_header())
    np.testing.assert_allclose(result["image"][0, :, 0, 0], [-np.pi, 0], atol=1e-6)


@pytest.mark.parametrize("bits", [8, 12, 15])
def test_bits_stored_is_read_from_base64_minihead(bits):
    minihead = base64.b64encode(f'<ParamLong."BitsStored">{{ {bits} }}'.encode()).decode()
    assert meta.bits_stored({"IceMiniHead": minihead}) == bits


@pytest.mark.parametrize("value", [{}, {"IceMiniHead": None}, {"IceMiniHead": "not base64"},
                                        {"IceMiniHead": base64.b64encode(b"unrecognized").decode()}])
def test_bits_stored_defaults_for_missing_or_malformed_metadata(value):
    assert meta.bits_stored(value) == 12


def test_output_metadata_is_copied_and_custom_keys_are_preserved():
    original = ismrmrd.Meta({"Custom": "kept", "DataRole": "original"})
    result = meta.output_meta(original, 4095)
    assert result["Custom"] == "kept"
    assert result["DataRole"] == "Image"
    assert result["WindowCenter"] == "2048.0"
    assert original["DataRole"] == "original"


def test_output_images_preserve_geometry_headers_and_metadata(mrd_header):
    items = [image(1, z=3), image(2, z=4)]
    inputs = assembly.assemble_image_inputs(items, mrd_header())
    result = formatting.format_output_images(inputs["image"], inputs)
    assert [item.slice for item in result] == [3, 4]
    np.testing.assert_allclose(result[0].position, items[0].position)
    assert max(item.data.max() for item in result) == 4095
    assert all(item.image_type == ismrmrd.IMTYPE_MAGNITUDE for item in result)
    assert ismrmrd.Meta.deserialize(result[0].attribute_string)["Custom"] == "preserved"


def test_image_output_requires_original_shape():
    with pytest.raises(ValueError, match="keep the input shape"):
        formatting.as_volume(np.ones((5, 7)), (1, 1, 6, 8))


def test_complex_image_output_uses_magnitude():
    result = formatting.as_volume(np.full((6, 8), 3 + 4j), (1, 1, 6, 8))
    np.testing.assert_array_equal(result, 5)
