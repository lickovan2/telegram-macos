import sys
path = sys.argv[1] + "/src/event/event_windows.c"
text = open(path, encoding="utf-8", newline="").read().replace("\r\n", "\n")
for old, new in ((
    "\tHANDLE hPipe = (HANDLE)dmn->dmn_ident;\n\tdo {\n\t\tchar cBuffer[1];", "\tHANDLE hPipe = (HANDLE)dmn->dmn_ident;\n\tDWORD dwIdle = 0;\n\tdo {\n\t\tchar cBuffer[1];"), (
    "\t\t\tSleep(0);\n\t\t\tcontinue;", "\t\t\tSleep(dwIdle++ < 200 ? 0 : 1);\n\t\t\tcontinue;"), (
    "\t\t\t\t// This can happen with a zero-byte write. Try again.\n\t\t\t\tcontinue;", "\t\t\t\t// This can happen with a zero-byte write. Try again.\n\t\t\t\tSleep(dwIdle++ < 200 ? 0 : 1);\n\t\t\t\tcontinue;"), (
    "\t\t// Make sure the muxnote stays alive until the packet is dequeued\n\t\t_dispatch_muxnote_retain(dmn);\n\n\t\t// The lpOverlapped", "\t\tdwIdle = 0;\n\n\t\t// Make sure the muxnote stays alive until the packet is dequeued\n\t\t_dispatch_muxnote_retain(dmn);\n\n\t\t// The lpOverlapped")):
    assert text.count(old) == 1, (text.count(old), old)
    text = text.replace(old, new)
open(path, "w", encoding="utf-8", newline="\n").write(text)
