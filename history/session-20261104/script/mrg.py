# Archived work script (2026-11-04). It resolved a merge conflict in the Italian TODO.md and
# README.md of the time. The strings were translated into English on 2026-11-30, so they no
# longer match any file: kept only as a record, do not run it.
import re,sys
p='TODO.md'; s=open(p,encoding='utf-8').read()
c=list(re.finditer(r'<<<<<<< HEAD\n(.*?)=======\n(.*?)>>>>>>> origin/main\n',s,re.S))
assert len(c)==2
first=c[0].group(1)
mine=c[1].group(1).split('\n'); theirs=c[1].group(2)
t=theirs.split('- [ ] Software EC dump:')[0]
dump="""- [x] Attempts with `ifu.efi /S 128`: `ITEFW.bin` 0 bytes (`EC versions/EC0400_dump1/2.bin`), `SPIDeviceID= FF FF FF FF`, ACK ok,
  abrupt power-off. Status 0x66=0x00, DC power + battery. Cause: `0xFE` reset before `fclose`, not `size=0`. The software route works with `/k /j`
"""
blk=t+dump+mine[0]+'\n'+'\n'.join(mine[1:])
s=s[:c[0].start()]+first+s[c[0].end():c[1].start()]+blk+s[c[1].end():]
a="- [ ] Clarify bytes `0x4A-0x4B` (`26 E6` in EC0416, `F9 0C` in the old build)"
assert s.count(a)==1
s=s.replace(a,"- [ ] Clarify bytes `0x4A-0x4B` (`AF 5B` in V0.4.0, `26 E6` in EC0416, `F9 0C` in the old build)")
assert '<<<<' not in s
open(p,'w',encoding='utf-8').write(s)
p='README.md'; s=open(p,encoding='utf-8').read()
for a,b in (("- The machine's behaviour at the end of the dump was not recorded. The EC restarts without a real reset: power off straight away with `reset -s`.\n",
 "- With `/S 128` alone an abrupt power-off was observed. With `/k /j` the behaviour at the end of the dump was not recorded: the EC restarts without a real reset, so power off straight away with `reset -s`.\n"),
 ("- **Flash ID:** `write` only accepts `ff ff fe`. It is not verified that the IT5571 returns it.",
  "- **Flash ID:** `write` only accepts `ff ff fe`. It is not verified that the IT5571 returns it: `ifu` on the board printed `SPIDeviceID= FF FF FF FF`, to be compared with `isp id`.")):
    assert s.count(a)==1,a
    s=s.replace(a,b)
open(p,'w',encoding='utf-8').write(s)
