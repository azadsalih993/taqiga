# دامەزراندن لەسەر PythonAnywhere (بەخۆڕایی، بەبێ کارتی بانکی)

ناونیشان: **https://USERNAME.pythonanywhere.com** — لە هەموو کۆمپیوتەر و مۆبایلێک.

## ١. Web app
1. **pythonanywhere.com** ← بچۆ ژوورەوە ← لە سەرەوە **Web**.
2. **Add a new web app** ← **Next** ← **Manual configuration** ← **Python 3.10** ← **Next**.

## ٢. دامەزراندن (یەک فەرمان)
1. لە سەرەوە **Consoles** ← **Bash**.
2. ئەمە بنووسە و Enter دابگرە:
   ```
   curl -fsSL https://raw.githubusercontent.com/azadsalih993/taqiga/main/deploy/pythonanywhere-setup.sh | bash
   ```
3. لە کۆتاییدا **کۆدی دامەزراندن** و ڕێنمایی دەنووسێت.

## ٣. تەواوکردنی Web app
لە **Web**:
- **Virtualenv**: `/home/USERNAME/taqiga-venv`
- **Force HTTPS**: Enabled
- دوگمەی سەوزی **Reload**.

## ٤. باکئەپی ڕۆژانە
**Tasks** ← کاتێک هەڵبژێرە ← فەرمان:
```
/home/USERNAME/taqiga-venv/bin/python /home/USERNAME/taqiga/deploy/daily_task.py
```

## ٥. یەکەم چوونەژوورەوە و گواستنەوەی داتا
- ناونیشانەکە بکەرەوە ← کۆدی دامەزراندن ← بەڕێوەبەر دروست بکە.
- داتای ئێستا: لە کۆمپیوتەر باکئەپ دابگرە ← لە سێرڤەر «هێنانی فایلی باکئەپ» ← گەڕاندنەوە.
- کۆپی بۆ کۆمپیوتەر: سێرڤەر ← باکئەپ ← کلیلی هاوکاتکردن؛ کۆمپیوتەر ← باکئەپ ← کۆپی لە سێرڤەری ئینتەرنێتەوە.

## سنوورەکانی ئەکاونتی بەخۆڕایی
- **512 MB** شوێن — تەنها ٣ باکئەپی نوێ لەسەر سێرڤەر دەمێنێتەوە؛ مێژووی تەواو لەسەر کۆمپیوتەرەکەتە.
- هەر **٣ مانگ** جارێک لە **Web** دوگمەی **"Run until 3 months from today"** دابگرە.
- نوێکردنەوەی بەرنامە: Bash ← هەمان فەرمانی بەشی ٢ ← Reload.
