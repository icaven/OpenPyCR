#!/usr/bin/env python3
import time
from openpcrlib import OpenPCR
from sys import argv, stdin


def PlainMonitor():
    prev_lines = 0
    try:
        while True:
            try:
                S = Dev.readstatus()
            except RuntimeError as e:
                out = [str(e)]
            else:
                state = S.get('state', '')
                if state == 'complete':
                    out = ["Program complete."]
                elif state in ('stopped', 'ready'):
                    out = [
                        f"System {state}. No program running. Job: {S.get('job', '?')}",
                        f"Block: {S.get('blocktemp', '?')}°C, Lid: {S.get('lidtemp', '?')}°C, Contrast: {S['contrast']}",
                    ]
                else:
                    out = [
                        f"Program:  {S.get('program', '?')}",
                        f"Step:     '{S.get('currentstep', '?')}' of cycle {S.get('cycle', '?')}",
                        f"Job:      {S.get('job', '?')}",
                        f"Block:    {S.get('blocktemp', '?')}°C, Lid: {S.get('lidtemp', '?')}°C",
                        f"Remain:   {S.get('timeleft', '?')}",
                    ]
            out.append("Ctrl-C to exit")
            if prev_lines:
                print(f"\033[{prev_lines}A\033[J", end="", flush=True)
            for line in out:
                print(f"\r\033[K{line}")
            prev_lines = len(out)
            time.sleep(1)
    except KeyboardInterrupt:
        pass


def usage():
    print("Usage: openpycr [option] <args..>\nOptions:")
    print(" status - Print a one-time status message.")
    print(" monitor - Open a monitor for OpenPCR device")
    print(" sendstring <string> - Send a program string to the device")
    print(" sendprogram <file> - Upload a program from flat text file or\n       stdin (use '-') to the device")
    print(" stop - Send a stop signal to the device")
    print(
        " log <interval> <file> - Append csv-formatted log data every\n       <interval> seconds to a file or stdout (use '-')")
    print(" proghelp - Print information on how to format programs.")
    print(" about - Print an informative message about OpenPyCR.")


Dev = None


def initOpenPCR():
    try:
        Dev = OpenPCR()
        return Dev
    except RuntimeError:
        print("OpenPCR not available at specified mountpoint.")
        exit()  # Cut losses!


if __name__ == '__main__':
    if len(argv) < 2:
        usage()
    elif argv[1] == 'status':
        Dev = initOpenPCR()
        Dev.printstatus()
    elif argv[1] == 'monitor':
        Dev = initOpenPCR()
        PlainMonitor()
    elif argv[1] == 'sendstring':
        Dev = initOpenPCR()
        if len(argv) != 3:
            print("You must provide a program string.")
            usage()
        else:
            print("Sending: " + argv[2])
            Dev.sendprogram(argv[2])
    elif argv[1] == 'sendprogram':
        Dev = initOpenPCR()
        if len(argv) != 3:
            print("You must provide a file to upload. Use '-' for stdin.\n Programs must be in YAML format.")
            usage()
        else:
            if argv[2] == '-':
                Program = stdin.read().strip()
                print(Program)
                Dev.sendprogram(Program)
            else:
                with open(argv[2], encoding='utf-8', mode='r') as ReadIn:
                    Program = ReadIn.read().strip()
                Dev.sendprogram(Program)
    elif argv[1] == 'log':
        Dev = initOpenPCR()
        if len(argv) != 4:
            print("You must provide a logging interval and an output.\n Use '-' to specify stdout.")
            usage()
        else:
            interval = int(argv[2])
            if argv[3] == '-':
                while True:
                    LogLine = Dev.csvstatus()
                    if LogLine == 'Complete':
                        break  # Don't provide feedback, might break piping.
                    if LogLine == 'Inactive':
                        print("Program not running; OpenPCR Inactive.")
                        break
                    print(LogLine)
                    time.sleep(interval)
            else:
                logfile = argv[3]
                with open(logfile, encoding='utf-8', mode='a') as LogFile:
                    while True:
                        LogLine = Dev.csvstatus()
                        if LogLine == 'Complete':
                            print("Program complete, no more logs to give.")
                            break
                        elif LogLine == 'Inactive':
                            print("Program not running; OpenPCR Inactive.")
                            break
                        else:
                            LogFile.write(LogLine + '\n')
                        time.sleep(interval)
    elif argv[1] == 'about':
        with open("README.md", encoding='utf-8', mode='r') as ReadIn:
            AboutMsg = ReadIn.read()
        print(AboutMsg)
    elif argv[1] == 'proghelp':
        with open("PROGHELP.txt", encoding='utf-8', mode='r') as f:
            print(f.read())
