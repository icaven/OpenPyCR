import glob
import os
import sys
import time

from fat_reader import read_fat_file_raw

PROGRAM_READ_DELAY_SECS = 2  # Wait for device to read newly written CONTROL.TXT before checking status.


class OpenPCR:
    def __init__(self, devicepath=''):
        self.platform = sys.platform[:3]
        # Linux 	'lin'
        # Windows	'win'
        # Cygwin 	'cyg'
        # Mac OS X	'dar'
        # OS/2 (/EMX)	'os2'
        
        if not devicepath:  # i.e. if none was passed at object initiation
            self.devicepath = self.DefaultPlatformPath()
        else:
            self.devicepath = devicepath  # Just assume user knows what s/he is doing
        
        if not os.path.exists(self.devicepath):
            raise RuntimeError("Device path '{0}' does not exist. Is OpenPCR turned on?".format(self.devicepath))
    
    def DefaultPlatformPath(self):
        """Checks "usual" mount locations on supported platforms and returns directory if successful."""
        if self.platform == 'lin':
            # Search common Linux mount locations, including user-session mounts (e.g. /media/<user>/OPENPCR).
            candidates = glob.glob('/media/*/OPENPCR/') + ['/media/OPENPCR/', '/mnt/OPENPCR/']
            for path in candidates:
                if os.path.exists(path):
                    return path
            print("Could not find OPENPCR device. Is it turned on and mounted?")
            return ''
        elif self.platform == 'win':
            print("Windows not yet supported. You can try manually invoking the OpenPCR() object with a "
                  "'devicepath' argument consisting of the openpcr mountpoint, if you like; be sure to "
                  "share your results if it works!")
            return ''
        elif self.platform == 'dar':
            candidates = ['/Volumes/OPENPCR/']
            for path in candidates:
                if os.path.exists(path):
                    return path
            print("Could not find OPENPCR device. Is it turned on and mounted?")
            return ''
        elif self.platform == 'os2':
            print("OS/2 not yet supported. You can try manually invoking the OpenPCR() object with a "
                  "'devicepath' argument consisting of the openpcr mountpoint, if you like; be sure to "
                  "share your results if it works!")
            return ''
        elif self.platform == 'cyg':
            print("Cygwin not yet supported. You can try manually invoking the OpenPCR() object with a "
                  "'devicepath' argument consisting of the openpcr mountpoint, if you like; be sure to "
                  "share your results if it works!")
            return ''
        print("Unrecognised platform '{0}'; cannot determine device path.".format(self.platform))
        return ''
    
    def sendprogram(self, program):
        """Sends a program to the OpenPCR and prints verification if successful."""
        if not self.devicepath:
            raise RuntimeError("No device path set.")
        Status = self.readstatus()
        CurrentNonce = Status.get('nonce', 0)
        #        CurrentNonce = 65534 # For debugging purposes only, replace with the above..
        if CurrentNonce < 65535:  # Max int size on arduino; wrap around to avoid bugs.
            NewNonce = CurrentNonce + 1
        else:
            NewNonce = 1
        NonceCMD = 'd=' + str(NewNonce)
        
        # Chop up program string, insert nonce, and reassemble for sending.
        dissectedprogram = program.split("&")
        for item in dissectedprogram:
            if item[0] == 'd':  # If there's already a nonce in this program for some reason..
                print("Found existing nonce value ('d=xxx') in program. Removing..")
                noncelistindex = dissectedprogram.index(item)  # Find index to delete first..
                del (dissectedprogram[noncelistindex])  # Then kill it with fire.
        
        dissectedprogram.insert(1, NonceCMD)  # Add new nonce to program.
        assembledprogram = "&".join(dissectedprogram)  # Reassembles YAML-formatted program.
        is_start = 'c=start' in assembledprogram
        self._sendprogram(assembledprogram)

        time.sleep(PROGRAM_READ_DELAY_SECS)
        for _ in range(6):
            try:
                Status = self.readstatus()
                state = Status.get('state')
                nonce_ok = Status.get('nonce') == NewNonce
                if is_start:
                    job = Status.get('job', '').lower()
                    if state in ('running', 'complete', 'lidwait') or job.startswith(('heating', 'cooling', 'holding')):
                        print("Program sent successfully!")
                        return
                    time.sleep(1)  # keep polling until device enters running/heating state
                else:
                    if nonce_ok:
                        print("Program sent successfully!")
                        return
                    break  # stop command: device didn't acknowledge
            except Exception:
                # STATUS.TXT may be transiently unreadable while the device rewrites it.
                time.sleep(1)
        else:
            raise RuntimeError("OpenPCR not responding after 6 attempts.")
        raise RuntimeError("Device did not acknowledge the program (nonce unchanged).")
    
    def _sendprogram(self, program):
        if not self.devicepath:
            raise RuntimeError("No device path set.")
        with open(self.devicepath + 'CONTROL.TXT', encoding='utf-8', mode='w') as ProgramPipe:
            ProgramPipe.write(program)
            ProgramPipe.flush()
            os.fsync(ProgramPipe.fileno())
    
    def test(self):
        if not self.devicepath:
            raise RuntimeError("No device path set.")
        self.sendprogram('s=ACGTC&c=start&n=OpenPyCR Test Program&p=(20[10|45|TestStep1][20|25|TestStep2])')
    
    def stop(self):
        if not self.devicepath:
            raise RuntimeError("No device path set.")
        self.sendprogram('s=ACGTC&c=stop')
    
    def _read_status(self):
        """Read STATUS.TXT bypassing the OS page cache. Returns a UTF-8 string, or None on failure."""
        path = self.devicepath + "STATUS.TXT"
        if self.platform == 'lin':
            fd = os.open(path, os.O_RDONLY)
            try:
                os.posix_fadvise(fd, 0, 0, os.POSIX_FADV_DONTNEED)
                return os.read(fd, 4096).rstrip(b'\x00').decode('utf-8').strip()
            except OSError:
                return None
            finally:
                os.close(fd)
        elif self.platform == 'dar':
            import subprocess

            # Get the raw device node for the mounted volume
            result = subprocess.run(
                ['df', self.devicepath],
                capture_output=True, text=True
            )
            # example df output: "/dev/disk2s1  ..."
            dev_node = result.stdout.splitlines()[-1].split()[0]
            raw_node = dev_node.replace('/dev/disk', '/dev/rdisk')  # rdisk = raw device

            try:
                return read_fat_file_raw(raw_node, 'STATUS.TXT')
            except NotImplementedError:
                return None
        return None

    def readstatus(self):
        """Reads STATUS.TXT and translates output into a dictionary of values."""
        if not self.devicepath:
            raise RuntimeError("No device path set.")
        statustxt = self._read_status()
        if statustxt is None:
            raise RuntimeError("Could not read device status.")
        statustxt = statustxt.replace('\x00', '')
        statusdict = {}
        entries = statustxt.split("&")
        for entry in entries:
            if '=' not in entry:
                continue
            key, val = entry.split("=", 1)
            val = val.strip()
            if key == 's':  # State: running, stopped, etc.
                statusdict['state'] = val
            elif key == 't':  # Job: Heating/Cooling/Holding/Idle
                statusdict['job'] = val
            elif key == 'b':  # Temperature of the block; Celsius.
                statusdict['blocktemp'] = float(val)
            elif key == 'l':  # Temperature of the lid; Celsius.
                statusdict['lidtemp'] = float(val)
            elif key == 'e':  # Elapsed seconds.
                statusdict['elapsedsecs'] = int(val)
            elif key == 'r':  # Remaining seconds (accuracy?).
                secs = int(val)  # Converts from string to int.
                mins = int(secs / 60)  # int() omits decimals.
                hours = int(mins / 60)
                statusdict['secsleft'] = secs
                statusdict['minsleft'] = mins
                statusdict['hoursleft'] = hours
                # Remainders, for hours:mins:seconds
                extramins = mins - (hours * 60)
                extrasecs = secs - (mins * 60)
                formattedtime = '{0:d}:{1:02d}:{2:02d}'.format(hours, extramins, extrasecs)
                statusdict['timeleft'] = formattedtime
            elif key == 'p':  # Name of current step, if given.
                statusdict['currentstep'] = val
            elif key == 'c':  # Cycle number.
                statusdict['cycle'] = int(val)
            elif key == 'n':  # Program name, if given.
                statusdict['program'] = val
            elif key == 'o':  # Contrast.
                statusdict['contrast'] = int(val)
            elif key == 'd':
                # The "number-used-once" that helps verify program sending.
                # No other function, generally safe to ignore except when
                # testing program delivery.
                statusdict['nonce'] = int(val)
        return statusdict
    
    def csvstatus(self, keyorder=None):
        """Calls readstatus and formats output for logging to csv.

        keyorder is a list of dictionary keys to use, in desired order, when
        formatting output. The default provides the elapsed time in seconds,
        current cycle number, and temperature of the block."""
        if keyorder is None:
            keyorder = ['elapsedsecs', 'cycle', 'blocktemp']
        if not self.devicepath:
            raise RuntimeError("No device path set.")
        S = self.readstatus()
        if (S.get('state', 'stopped') == 'stopped') or (S.get('job', 'idle') == 'idle'):
            return 'Inactive'  # OpenPCR not running, will probably raise keyerrors below if we proceed.
        if S.get('state') == 'complete':
            return 'Complete'
        thisline = []
        try:
            for key in keyorder:
                thisline.append(str(S[key]))
            return ','.join(thisline)
        except KeyError:
            print(
                "Provided keys invalid. Available keys are: state, job, blocktemp, lidtemp, elapsedsecs, "
                "secsleft, minsleft, hoursleft, timeleft, currentstep, cycle, program, nonce.")
    
    def printstatus(self):
        """Calls readstatus and prints useful information to stdout."""
        if not self.devicepath:
            raise RuntimeError("No device path set.")
        S = self.readstatus()
        if S.get('state') == 'complete':
            print("Program complete.", end="")
            return None
        if S.get('state', 'stopped') == 'stopped':
            print("System ready. No program running.")
            idle_status = (f"Block: {S.get('blocktemp', '?')}°C, "
                           f"Lid: {S.get('lidtemp', '?')}°C, "
                           f"Contrast: {S.get('contrast', '?')}")
            print(idle_status, end="")
            return None
        PrettyStatus = '''Current Program: {0}
 Step '{1}' of cycle {2}
 Currently: {3}
 Block: {4}°C, Lid: {5}°C
 Remaining Time: {6}'''.format(S.get('program', '?'), S.get('currentstep', '?'),
                               S.get('cycle', '?'), S.get('job', '?'),
                               S.get('blocktemp', '?'), S.get('lidtemp', '?'),
                               S.get('timeleft', '?'))
        print(PrettyStatus, end="")
        return None
