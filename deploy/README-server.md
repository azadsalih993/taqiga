# دامەزراندنی بەرنامەی تاقیگە لەسەر ئینتەرنێت (بەخۆڕایی)

ئەنجام: ناونیشانێکی وەک **https://taqiga-azad.duckdns.org** کە لە هەر کۆمپیوتەر و مۆبایلێکەوە دەکرێتەوە،
و کۆمپیوتەرەکەی خۆت بە خۆکاری کۆپی باکئەپەکان لای خۆی هەڵدەگرێت.

| بەش | خزمەتگوزاری | نرخ |
|---|---|---|
| سێرڤەر | Oracle Cloud — Always Free | بەخۆڕایی (کارتی بانکی تەنها بۆ ناساندن) |
| ناونیشان | DuckDNS | بەخۆڕایی |
| HTTPS (قوفڵ) | Caddy + Let's Encrypt | بەخۆڕایی، خۆکار |

---

## ١-ب. ئەگەر دۆمەینی خۆت هەیە (بۆ نموونە لە Vercel) — پێشنیار
لە جیاتی DuckDNS، بەشێکی دۆمەینەکەت بەکاربهێنە، بۆ نموونە **lab.yourdomain.com**
(ماڵپەڕەکەی ئێستات لەسەر Vercel وەک خۆی دەمێنێت؛ تەنها `lab.` بۆ سێرڤەرەکە دەبێت).

1. پێشتر بەشی ٢ تا ٤ تەواو بکە تا **Public IP** ی سێرڤەرت هەبێت.
   بۆ ئەوەی IP هەرگیز نەگۆڕێت: Oracle ← **Networking → Reserved Public IPs → Reserve** ← پاشان لە سێرڤەرەکە
   (*Primary VNIC → IPv4 Addresses → Edit*) ئەو IP ـە ڕیزەرڤکراوە هەڵبژێرە.
2. بچۆ بۆ **vercel.com → Domains** ← دۆمەینەکەت ← **DNS Records** ← **Add**:
   - Type: `A`
   - Name: `lab`
   - Value: Public IP ی سێرڤەر
   - TTL: وەک خۆی
3. لە بەشی ٦، فەرمانەکە بەم شێوەیە بنووسە (بەبێ token ی DuckDNS):
   ```
   curl -fsSL https://raw.githubusercontent.com/azadsalih993/taqiga/main/deploy/install-server.sh | sudo bash -s -- lab.yourdomain.com
   ```
   HTTPS بۆ `lab.yourdomain.com` بە خۆکاری دروست دەبێت (چەند خولەکێک دوای زیادکردنی DNS).

> ئەگەر دۆمەینەکەت لە Vercel نییە و تەنها لەوێ بەکاری دەهێنیت، تۆماری `A` لەو شوێنەی زیاد بکە کە DNS ـەکەی بەڕێوە دەبات
> (ئەو شوێنەی Nameserver ـەکانی دۆمەینەکە ئاماژەی بۆ دەکەن).

بەشی ١ و ٥ (DuckDNS) ئیتر پێویست نین.

## ١. ناونیشان (DuckDNS) — ٥ خولەک
1. بچۆ بۆ **https://www.duckdns.org** و بە ئەکاونتی Google بچۆ ژوورەوە.
2. لە خانەی `sub domain` ناوێک بنووسە (بۆ نموونە `taqiga-azad`) و **add domain** دابگرە.
3. **token** ـەکەی سەرەوەی پەڕەکە کۆپی بکە و هەڵیبگرە.

## ٢. ئەکاونتی Oracle Cloud — ١٥ خولەک
1. بچۆ بۆ **https://www.oracle.com/cloud/free** ← **Start for free**.
2. زانیارییەکان پڕ بکەرەوە. **Home Region** نزیکترین شوێن هەڵبژێرە (بۆ نموونە *UAE East (Dubai)* یان *Germany Central (Frankfurt)*). ⚠️ دواتر ناگۆڕدرێت.
3. کارتی بانکی بۆ ناساندن داوا دەکرێت؛ بۆ خزمەتگوزارییە Always Free هیچ پارەیەک ناکێشرێت.

## ٣. دروستکردنی سێرڤەر
1. **Compute → Instances → Create instance**.
2. **Image**: `Ubuntu 22.04` یان `24.04`.
3. **Shape**: `Ampere (VM.Standard.A1.Flex)` — 1 OCPU و 6 GB RAM.
   ئەگەر نووسی *Out of capacity*: `VM.Standard.E2.1.Micro` هەڵبژێرە (ئەویش بەخۆڕاییە و بەسە).
4. **Networking**: *Assign a public IPv4 address* چالاک بێت.
5. **Add SSH keys**: *Generate a key pair* ← **Save private key** (فایلەکە هەڵبگرە).
6. **Boot volume**: دەتوانیت تا 100 GB دابنێیت (بەخۆڕاییە تا 200 GB).
7. **Create** ← دوای چەند خولەکێک **Public IP address** دەردەکەوێت. کۆپی بکە.

## ٤. کردنەوەی پۆرتی 80 و 443
1. لە پەڕەی سێرڤەرەکە: **Primary VNIC → Subnet → Security Lists → Default Security List**.
2. **Add Ingress Rules** دوو جار:
   - Source CIDR `0.0.0.0/0` ، Protocol `TCP` ، Destination port `80`
   - Source CIDR `0.0.0.0/0` ، Protocol `TCP` ، Destination port `443`

## ٥. بەستنەوەی ناونیشان بە سێرڤەر
لە DuckDNS، لە تەنیشت ناوەکەت **current ip** بکە بە Public IP ی سێرڤەر و **update ip** دابگرە.

## ٦. دامەزراندنی بەرنامەکە (یەک فەرمان)
لە Windows، **Windows Terminal** یان **PowerShell** بکەرەوە:
```
ssh -i C:\Users\ناوت\Downloads\ssh-key.key ubuntu@PUBLIC_IP
```
پاشان ئەم فەرمانە (ناو و token ی خۆت دابنێ):
```
curl -fsSL https://raw.githubusercontent.com/azadsalih993/taqiga/main/deploy/install-server.sh | sudo bash -s -- taqiga-azad.duckdns.org DUCKDNS_TOKEN
```
لە کۆتاییدا دەنووسێت:
```
 ✓ بەرنامەکە کار دەکات
 ناونیشان:        https://taqiga-azad.duckdns.org
 کۆدی دامەزراندن: Ab12Cd34Ef
```

## ٧. یەکەم چوونەژوورەوە
1. ناونیشانەکە لە وێبگەڕ بکەرەوە.
2. **کۆدی دامەزراندن** + ناوی بەکارهێنەر + وشەی نهێنیی **بەهێز** (لانیکەم ١٠ پیت) بنووسە.
   (کۆدەکە بۆ ئەوەیە کەسێکی تر پێش تۆ نەبێتە بەڕێوەبەر.)

## ٨. گواستنەوەی داتای ئێستات بۆ سێرڤەر
1. لە بەرنامەی کۆمپیوتەرەکەت: **باکئەپ ← باکئەپی ئێستا** ← دوگمەی ⬇ داگرتن.
2. لە سێرڤەر: **باکئەپ ← هێنانی فایلی باکئەپ** ← فایلەکە هەڵبژێرە ← **گەڕاندنەوە** (RESTORE بنووسە).
3. هەموو ڕاپۆرت، وێنە، پڕۆژە و بەکارهێنەرەکان دەگوازرێنەوە (کۆدی QR ی ڕاپۆرتە چاپکراوەکانیش هەر دروستن).

## ٩. کۆپی باکئەپ بۆ کۆمپیوتەرەکەت (گرنگ)
1. لە سێرڤەر: **باکئەپ ← کلیلی هاوکاتکردن ← دروستکردنی کلیل** ← کلیلەکە کۆپی بکە.
2. لە بەرنامەی سەر کۆمپیوتەرەکەت: **باکئەپ ← کۆپی لە سێرڤەری ئینتەرنێتەوە**:
   ناونیشان (`taqiga-azad.duckdns.org`) + کلیل ← **پاشەکەوتکردن** ← **ئێستا کۆپی بکە**.
3. لەمەودوا هەر ٦ کاتژمێر جارێک (کاتێک بەرنامەکە لەسەر کۆمپیوتەرەکەت کراوەیە) نوێترین باکئەپ دادەبەزێت،
   دەپشکنرێت و لە فۆڵدەری باکئەپی کۆمپیوتەرەکەت هەڵدەگیرێت. ئەگەر فلاشیشت دیاری کردبێت، بۆ ئەویش کۆپی دەکرێت.

## ١٠. مۆبایل
لە ئەپی Android ناونیشانەکە بنووسە: `taqiga-azad.duckdns.org` — لە هەموو شوێنێک کار دەکات.

---

### نوێکردنەوەی بەرنامە لەسەر سێرڤەر
```
ssh -i ssh-key.key ubuntu@PUBLIC_IP
sudo taqiga-update
```

### تێبینییە گرنگەکان
- **سەلامەتی**: وشەی نهێنیی بەهێز بەکاربهێنە؛ دوای ٥ هەوڵی هەڵە چوونەژوورەوە ٥ خولەک دادەخرێت. پەیوەندی هەمیشە HTTPS ـە.
- **Oracle Always Free**: ئەگەر سێرڤەرێکی بەخۆڕایی بۆ ماوەیەکی درێژ زۆر کەم بەکاربهێنرێت، Oracle دەتوانێت ڕایبگرێت.
  بۆ دڵنیایی: لە Oracle ← *Upgrade to Pay As You Go* (هەر بەخۆڕایی دەمێنێتەوە تا لە سنووری Always Free دەرنەچیت).
  بە هەر حاڵ، کۆپییەکانی سەر کۆمپیوتەرەکەت (بەشی ٩) داتاکانت دەپارێزن.
- **لۆگ**: `journalctl -u taqiga -n 100` — **دۆخ**: `systemctl status taqiga caddy`.
