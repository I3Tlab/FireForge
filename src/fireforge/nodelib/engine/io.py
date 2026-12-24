
def pass_input(data):
    return data


def pass_output(data):
    return data


def reconstruction_inputs(pipeline_inputs):
    return (
        pipeline_inputs["kspace"],
        pipeline_inputs["reference_kspace"],
        pipeline_inputs["noise"],
        pipeline_inputs["phasecorr"],
        pipeline_inputs["navigator"],
        pipeline_inputs["sampling_mask"],
        pipeline_inputs["reference_mask"],
        pipeline_inputs["acquisition_headers"],
        pipeline_inputs["reference_headers"],
        pipeline_inputs["mrd_header"],
    )

# don't really need these, just following engine philosophy


def image_inputs(pipeline_inputs):
    return (
        pipeline_inputs["image"],
        pipeline_inputs["image_headers"],
        pipeline_inputs["image_meta"],
        pipeline_inputs["mrd_header"],
    )
