# Private PDF Archive — GitHub-ready (বাংলা)

**প্রবেশাধিকার: Private · ফাইল: PDF · খরচ: যতটা সম্ভব শূন্য।**

এই অ্যাপ ZIP-এর ভেতরের PDF থেকে টেক্সট বের করে SQLite FTS5-এ ইনডেক্স করে। লগইন ছাড়া সার্চ/ইমপোর্ট করা যায় না। PDF, ZIP, database GitHub-এ রাখা হবে না।

## Free hosting-এর বাস্তবতা
GitHub হলো source-code রাখার জায়গা, ১–১০ GB ব্যক্তিগত PDF-এর storage বা search server নয়। GitHub Pages/Cloudflare Pages static hosting দিয়ে এই Flask+SQLite private app চালানো যায় না। বিনামূল্যে ১–১০ GB persistent private storage ও compute নিশ্চিত নয়।

**নিরাপদ ফ্রি শুরু:** Windows PC-তে অ্যাপ চালিয়ে Tailscale private network-এ অনুমোদিত সদস্যদের প্রবেশ দিন। PC চালু ও অনলাইনে থাকতে হবে। Tailscale free plan-এর বর্তমান সীমা/শর্ত তাদের ওয়েবসাইটে যাচাই করুন। Public port forwarding করবেন না।

## Windows setup
1. Python 3.11+ ইনস্টল করুন; Add Python to PATH নির্বাচন করুন।
2. ZIP extract করে `setup.bat` চালান।
3. `.env` খুলে `APP_SECRET`-এ ৩২+ অক্ষরের random secret দিন। PowerShell:
   `python -c "import secrets; print(secrets.token_urlsafe(48))"`
4. `run.bat` চালান।
5. `http://127.0.0.1:5000/setup` খুলে ১৪+ অক্ষরের অ্যাডমিন পাসওয়ার্ড তৈরি করুন।

## Private access
1. Windows-এ Tailscale ইনস্টল করে account sign-in করুন।
2. শুধু অনুমোদিত সদস্যদের Tailnet-এ যোগ করুন; MFA চালু রাখুন।
3. Tailscale Serve দিয়ে local app-কে Tailnet-এ HTTPS-এ প্রকাশ করুন; বর্তমান Tailscale documentation অনুসরণ করুন। CLI-তে সমর্থিত হলে `tailscale serve --bg http://127.0.0.1:5000`।
4. Tailnet-এর বাইরে URL শেয়ার করবেন না। PC বন্ধ থাকলে অ্যাপ বন্ধ থাকবে।
5. এই starter-এ একটি shared admin account; আলাদা user, roles ও audit log নেই। বহু ব্যবহারকারীর জন্য পরবর্তী upgrade প্রয়োজন।

## ZIP/PDF indexing
- ZIP-গুলো local folder-এ রাখুন, যেমন `D:\VoterZIP`; dashboard-এ path দিন।
- ZIP-এর PDF ইনডেক্স হবে; duplicate PDF SHA-256 দিয়ে বাদ।
- প্রতি PDF ২৫০ MB, প্রতি ZIP ২,০০০ PDF entry এবং ২ GB expanded size সীমা।
- Scanned PDF-এ selectable text না থাকলে OCR ছাড়া সার্চ হবে না।
- ১–১০ GB ইনডেক্স করতে সময়/RAM/CPU লাগতে পারে; ছোট ব্যাচে চালান।

## GitHub upload
1. GitHub-এ **Private repository** তৈরি করুন।
2. `app.py`, `requirements.txt`, `.gitignore`, `.env.example`, `setup.bat`, `run.bat`, `README_BN.md`, `LICENSE.txt` commit করুন।
3. `data/`, `.env`, PDF, ZIP, database কখনো push করবেন না।
4. ভুল করে sensitive data push হলে commit মুছলেই history থেকে যায়; history purge ও credentials rotate করতে হবে।

## Security & limitations
- App শুধু `127.0.0.1`-এ bind করে; password hash, CSRF token, HttpOnly/SameSite cookie, ৩০ মিনিট session expiry, login throttling, no-store headers।
- Login throttling process-local; server restart হলে counter reset হয়।
- এই starter-এ encryption-at-rest, পৃথক user roles, audit trail, automated backups নেই। Windows device encryption (BitLocker) ও encrypted backup ব্যবহার করুন।
- ভোটার তথ্য সংবেদনশীল। আইনগত অনুমতি ও প্রয়োজনীয়তা নিশ্চিত করুন; অননুমোদিত কাউকে access দেবেন না।
- এটি PDF text full-text search; নাম/পিতা/মাতা আলাদা field parser নয়। OCR/structured parsing পরবর্তী উন্নয়ন।
