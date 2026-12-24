import shutil
import os
from datetime import datetime

from fireforge import constants

def save_logdump():
    logs = [f for f in os.listdir(constants.LOG_PATH) if os.path.isfile(os.path.join(constants.LOG_PATH, f))]
    logdump_path = os.path.join(constants.LOGDUMP_PATH, f'ldmp_{datetime.now().strftime("%Y_%m_%d_%H_%M_%S")}')
    
    os.makedirs(logdump_path, exist_ok=True)
    [shutil.copy2(os.path.join(constants.LOG_PATH, log), logdump_path) for log in logs]