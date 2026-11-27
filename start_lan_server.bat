@echo off
REM ============================================================
REM  سێرڤەری تۆڕ: ئەم کۆمپیوتەرە دەبێتە سێرڤەر و کۆمپیوتەرەکانی تر
REM  لە وێبگەڕەکەیانەوە دەچنە ژوورەوە:  http://IP-ی-ئەم-کۆمپیوتەرە:8765
REM  یەکەمجار وەک Administrator جێبەجێی بکە بۆ کردنەوەی فایەروۆڵ.
REM ============================================================
cd /d %~dp0
netsh advfirewall firewall show rule name="ConstructionLab" >nul 2>&1 || netsh advfirewall firewall add rule name="ConstructionLab" dir=in action=allow protocol=TCP localport=8765
if exist ConstructionLab.exe ( ConstructionLab.exe --lan --server ) else ( .venv\Scripts\python run.py --lan --server )
