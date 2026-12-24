import os

import h5py
import numpy as np
from skimage.metrics import structural_similarity


def get_data(path):
    slices = []
    if not os.path.exists(path):
        raise ValueError('No image data found.')
    with h5py.File(path, "r") as f:
        if not f.keys():
            raise ValueError('No image data found.')
        newest = list(f.keys())[-1]  # one group per run, named by time
        group = f[newest]
        img_keys = [k for k in group.keys() if k.startswith('image_')]
        if img_keys:
            img_keys.sort(key=lambda x: int(x.split('_')[1]) if x.split('_')[1].isdigit() else x)
        elif 'data' in group:
            img_keys = ['']
        else:
            raise ValueError('No image data found.')

        for k in img_keys:
            data = group[k]['data'][:] if k else group['data'][:]
            if np.iscomplexobj(data) or np.issubdtype(data.dtype, np.complexfloating):
                data = np.abs(data)
            sq = data.squeeze()
            if sq.ndim == 2:
                slices.append(sq)
            elif sq.ndim == 3:
                for i in range(sq.shape[0]):
                    slices.append(sq[i])
            elif sq.ndim > 3:
                reshaped = sq.reshape(-1, sq.shape[-2], sq.shape[-1])
                for i in range(reshaped.shape[0]):
                    slices.append(reshaped[i])
    if not slices:
        raise ValueError('No image data found.')
    return np.stack(slices)


def compute_metrics(rdata, tdata):
    rdata = np.abs(np.asarray(rdata, dtype=np.complex128))
    tdata = np.abs(np.asarray(tdata, dtype=np.complex128))

    if rdata.shape != tdata.shape:
        raise ValueError(f'Image shapes do not match! : {rdata.shape} and {tdata.shape}.')
    if not rdata.size:
        raise ValueError('Image data is empty.')
    if not np.isfinite(rdata).all() or not np.isfinite(tdata).all():
        raise ValueError('Image data contains NaN or infinite values.')
    if rdata.ndim < 2 or min(rdata.shape[-2:]) < 3:
        raise ValueError('SSIM requires images of at least 3 x 3 pixels.')

    mse = float(np.mean((rdata - tdata) ** 2))
    energy = float(np.mean(rdata ** 2))
    peak = float(np.max(rdata))
    nmse = mse / energy if energy else (0.0 if mse == 0 else np.inf)

    if mse == 0:
        psnr = np.inf
    elif peak == 0:
        psnr = -np.inf
    else:
        psnr = 20 * np.log10(peak / np.sqrt(mse))

    # Compare spatial slices, keeping the reference range fixed across the volume.
    data_range = float(np.ptp(rdata)) or peak or 1.0
    win_size = min(7, *rdata.shape[-2:])
    if win_size % 2 == 0:
        win_size -= 1
    rslices = rdata.reshape(-1, *rdata.shape[-2:])
    tslices = tdata.reshape(-1, *tdata.shape[-2:])
    ssim = np.mean([
        structural_similarity(reference, target, data_range=data_range, win_size=win_size)
        for reference, target in zip(rslices, tslices)
    ])

    return {'NMSE': nmse, 'PSNR (dB)': psnr, 'SSIM': ssim}


