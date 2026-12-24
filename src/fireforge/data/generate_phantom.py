import os

from fireforgeserver.generate_cartesian_shepp_logan_dataset import create

import fireforge.constants as constants

def generate_phantom(output, matrix_size, coils, oversampling, repetitions, acceleration, noise_level):
    if os.path.exists(os.path.join(constants.INPUT_DATA_PATH, output)):
        return (f"Phantom dataset {output} already exists. Please delete the existing file before generating a new one.", "ERR")
    
    create(filename=os.path.join(constants.INPUT_DATA_PATH, output), matrix_size=matrix_size, coils=coils, oversampling=oversampling, repetitions=repetitions, acceleration=acceleration, noise_level=noise_level)
    return (f'Generated phantom with the following params: file={output}, matrix_size={matrix_size}, coils={coils}, oversampling={oversampling}, repetitions={repetitions}, acceleration={acceleration}, noise_level={noise_level}', "OK")