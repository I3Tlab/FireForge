import json
import os
import re
import subprocess
import sys

import ismrmrd
import numpy as np
import pytest


pytestmark = pytest.mark.integration


def test_simultaneous_user_simulations_use_their_own_servers(tmp_path, mrd_header):
    processes = []
    script = '''
import json
import sys
from pathlib import Path
from fireforge.simu.simulation import run_simulation
from fireforge.state import state_manager

root = Path(sys.argv[1])
state_manager.init()
try:
    result = run_simulation('isolated', root / 'input.h5', root / 'output.h5', out_group='result')
    print(json.dumps(dict(result, output=str(result['output']))))
finally:
    state_manager.shutdown()
'''
    try:
        for uid, value in [('alice', 11), ('bob', 22)]:
            root = tmp_path / uid
            (root / 'compiled').mkdir(parents=True)
            (root / 'compiled' / 'isolated.py').write_text(f'''
FIREFORGE = True
import ismrmrd
import time

def process(connection, config, header):
    time.sleep(1)
    for item in connection:
        if isinstance(item, ismrmrd.Image):
            item.data[:] = {value}
            connection.send_image(item)
''')
            dataset = ismrmrd.Dataset(str(root / 'input.h5'), 'dataset')
            dataset.write_xml_header(mrd_header(nx=4, ny=4, nz=1).toXML('utf-8'))
            dataset.append_image('image_0', ismrmrd.Image.from_array(np.ones((4, 4), dtype=np.int16)))
            dataset.close()
            env = dict(os.environ, FIREFORGE_USER_ROOT=str(root))
            process = subprocess.Popen([sys.executable, '-c', script, str(root)], env=env,
                                       stdout=subprocess.PIPE, stderr=subprocess.PIPE, text=True)
            processes.append((process, root, value))

        ports = []
        for process, root, value in processes:
            stdout, stderr = process.communicate(timeout=40)
            assert process.returncode == 0, stderr
            result = json.loads(stdout)
            assert result['passed'], result
            assert 'Failed to load config' not in result['server_log']
            ports.append(int(re.search(r'Serving on port (\d+)', result['server_log']).group(1)))
            dataset = ismrmrd.Dataset(str(root / 'output.h5'), 'result', create_if_needed=False)
            try:
                image = dataset.read_image('image_0', 0)
                np.testing.assert_array_equal(image.data, value)
            finally:
                dataset.close()
        assert ports[0] != ports[1]
    finally:
        for process, root, value in processes:
            if process.poll() is None:
                process.kill()
            process.communicate()
