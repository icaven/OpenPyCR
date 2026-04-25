#!/usr/bin/env python3
import curses
import time
from openpcrlib import OpenPCR
from sys import argv, stdin


class CursesDisplay():
    def __init__(self, scr, dev):
        self.scr = scr
        self.dev = dev
    
    def monitor(self):
        self.scr.nodelay(1)  # Make self.scr.getch nonblocking.
        while True:
            self.printStatusMsg()
            time.sleep(1)
            char = self.scr.getch()
            if char != -1:
                break
    
    def writeln(self, string):
        self.scr.erase()  # Clear window
        self.scr.addstr(0, 0, string)
        self.scr.refresh()
    
    def printStatusMsg(self):
        S = self.dev.readstatus()
        try:
            PrettyStatus = 'Welcome to the OpenPyCR Real-time Monitor.\n'
            PrettyStatus += 'Current Program: {0}\n'.format(S['program'])
            PrettyStatus += ' Step "{0}" of cycle {1}\n'.format(S['currentstep'], str(S['cycle']))
            PrettyStatus += ' Currently: {0}\n'.format(S['job'])
            PrettyStatus += ' Block: {0}C, Lid: {1}C\n'.format(str(S['blocktemp']), str(S['lidtemp']))
            PrettyStatus += ' Remaining Time: {0}\n(Press any key to exit monitor mode)'.format(S['timeleft'])
        except KeyError:
            PrettyStatus = 'Run Finished.\n(Press any key to exit monitor mode)'
        self.writeln(PrettyStatus)


def CursesMonitor():
    stdscr = curses.initscr()
    curses.cbreak()
    try:
        Console = CursesDisplay(stdscr, Dev)
        Console.monitor()
    finally:
        curses.nocbreak()
        curses.endwin()


def usage():
    print("Usage: openpycr [option] <args..>\nOptions:")
    print(" status - Print a one-time status message.")
    print(" monitor - Open a curses monitor for OpenPCR device")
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
        CursesMonitor()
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
