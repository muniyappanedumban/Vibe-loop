"""RAJI reads a time, a reminder, a thing to remember and "stop everything" in English and 12 Indian languages, by rule (app/raji_said.py), and does the same thing at every door:
the typed chat, a talk, the RAJI page and the tasks page (app/raji_remind.py). A crisis and what RAJI never answers come before everything else. No model is asked anywhere here."""
import datetime as dt
import re
import pytest
from app import models as M, raji_said as R, rji_models
from app.config_resolver import BASE
from app.db import SessionLocal
from app.raji_parts import read_task
from app.rji_auto import parse_when, run_due
from app.rji_phone import DEFAULTS, parse
from app.rji_zero import CARE, refused

NOW = int(dt.datetime(2026, 12, 26, 10, 0, tzinfo=R.IST).timestamp() * 1000)      # a Saturday, ten in the morning
DAY = 86_400_000
# what is said => the text of the reminder | its time (?: none was said; "none": it is no reminder at all)
SAID = """
# English (now = Saturday 26 Dec, 10:00)
remind me to call Ravi at 3 pm => call Ravi | Sat 26 Dec 15:00
remind me to call Ravi => call Ravi | ?
remind me to call Ravi at 6 => call Ravi | Sat 26 Dec 18:00
remind me to call Ravi tomorrow evening => call Ravi | Sun 27 Dec 19:00
remind me to call Ravi tomorrow at 6 pm => call Ravi | Sun 27 Dec 18:00
tomorrow remind me to call Ravi at 9 => call Ravi | Sun 27 Dec 09:00
remind me tomorrow at 6 am to catch the bus => catch the bus | Sun 27 Dec 06:00
remind me to take my medicine every day at 8 am => take my medicine | Sun 27 Dec 08:00 daily
remind me to take my tablet at 9 pm every day => take my tablet | Sat 26 Dec 21:00 daily
every morning at 8 remind me to drink water => drink water | Sun 27 Dec 08:00 daily
remind me every monday at 9 am to send the report => send the report | Mon 28 Dec 09:00 weekly
remind me in 2 hours to drink water => drink water | Sat 26 Dec 12:00
remind me to drink water in 10 minutes => drink water | Sat 26 Dec 10:10
remind me in half an hour to switch off the pump => switch off the pump | Sat 26 Dec 10:30
remind me to pay the fee on 28 December => pay the fee | Mon 28 Dec 09:00
remind me to pay the fee on 28 December at 5 pm => pay the fee | Mon 28 Dec 17:00
remind me to pay the fee on the 5th => pay the fee | Tue 05 Jan 09:00
remind me to pay the fee on 28/12/2026 at 11 am => pay the fee | Mon 28 Dec 11:00
remind me to renew the licence on 3-1-2027 => renew the licence | Sun 03 Jan 09:00
set a reminder for 6 pm to call the tailor => call the tailor | Sat 26 Dec 18:00
set a reminder to pay rent tomorrow => pay rent | Sun 27 Dec 09:00
don't let me forget to call Amma at 7 pm => call Amma | Sat 26 Dec 19:00
please remind me to buy milk tonight => buy milk | Sat 26 Dec 21:00
remind me to call Amma on Friday at 6.30 pm => call Amma | Fri 01 Jan 18:30
remind me day after tomorrow at 4 to visit the bank => visit the bank | Mon 28 Dec 16:00
remind me at half past 6 to close the shop => close the shop | Sat 26 Dec 18:30
remind me at 18:30 to close the shop => close the shop | Sat 26 Dec 18:30
remind me every 2 hours to drink water => drink water | hourly
remind me to buy rat poison => buy rat poison | ?
remind me => | ?
don't remind me about that => none
this song reminds me of home => none
how do I set a reminder? => none
delete my reminder => none
what are my reminders => none
remind me what GST is => none
why did you remind me => none
remind Ravi to pay => none
hello there => none
# Hinglish
kal subah 9 baje Amma ko phone karna yaad dilana => Amma ko phone karna | Sun 27 Dec 09:00
mujhe kal shaam 6 baje dawa lene ki yaad dilana => dawa lene | Sun 27 Dec 18:00
roz raat 9 baje dawa lene ke liye yaad dila dena => dawa lene | Sat 26 Dec 21:00 daily
2 ghante baad paani peene ki yaad dilao => paani peene | Sat 26 Dec 12:00
aadhe ghante mein gas band karna yaad dila do => gas band karna | Sat 26 Dec 10:30
aaj raat 10 baje gate band karna yaad dilana => gate band karna | Sat 26 Dec 22:00
saadhe nau baje meeting hai, yaad dilana => meeting hai | Sat 26 Dec 21:30
paune 5 baje school jaana hai yaad dilana => school jaana hai | Sat 26 Dec 16:45
somvar ko 11 baje bank jaana yaad dilana => bank jaana | Mon 28 Dec 11:00
raat ko 2 roti banana yaad dilana => 2 roti banana | Sat 26 Dec 21:00
subah 2 goli lene ki yaad dilana => 2 goli lene | Sun 27 Dec 08:00
yeh gaana mujhe bachpan ki yaad dilata hai => none
yaad mat dilana => none
har 2 ghante mein paani peene ki yaad dilana => paani peene | hourly
kal yaad dilana => | Sun 27 Dec 09:00
ek reminder laga do kal subah 7 baje walk ka => walk | Sun 27 Dec 07:00
reminder kaise lagaye => none
kal 9 se 10 baje meeting ki yaad dilana => meeting | Sun 27 Dec 09:00
28 tarikh ko fees bharne ki yaad dilana => fees bharne | Mon 28 Dec 09:00
parso dopahar 3 baje doctor ke paas jaana yaad dilana => doctor ke paas jaana | Mon 28 Dec 15:00
raat 12 baje birthday wish karna yaad dilana => birthday wish karna | Sun 27 Dec 00:00
# Hindi
मुझे कल सुबह 9 बजे माँ को फ़ोन करने की याद दिलाना => माँ को फ़ोन करने | Sun 27 Dec 09:00
रोज़ रात ९ बजे दवा लेने के लिए याद दिलाओ => दवा लेने | Sat 26 Dec 21:00 daily
मुझे कल याद दिलाना => | Sun 27 Dec 09:00
साढ़े छह बजे दूध लाना याद दिला देना => दूध लाना | Sat 26 Dec 18:30
दो घंटे बाद गैस बंद करना याद दिलाना => गैस बंद करना | Sat 26 Dec 12:00
डेढ़ घंटे बाद फ़ोन चार्ज करना याद दिलाना => फ़ोन चार्ज करना | Sat 26 Dec 11:30
याद मत दिलाना => none
सोमवार को शाम 5 बजे मीटिंग की याद दिलाना => मीटिंग | Mon 28 Dec 17:00
हर सोमवार सुबह 10 बजे रिपोर्ट भेजना याद दिलाना => रिपोर्ट भेजना | Mon 28 Dec 10:00 weekly
28 दिसंबर को सुबह 8 बजे फीस भरना याद दिलाना => फीस भरना | Mon 28 Dec 08:00
# Marathi
उद्या सकाळी ९ वाजता आईला फोन करायची आठवण कर => आईला फोन करायची | Sun 27 Dec 09:00
साडेनऊ वाजता औषध घ्यायची आठवण करून दे => औषध घ्यायची | Sat 26 Dec 21:30
मला दररोज रात्री 9 वाजता गोळी घ्यायची आठवण करून द्या => गोळी घ्यायची | Sat 26 Dec 21:00 daily
दोन तासांनी पाणी पिण्याची आठवण कर => पाणी पिण्याची | Sat 26 Dec 12:00
udya sakali 9 vajta aaila phone karaychi aathvan kar => aaila phone karaychi | Sun 27 Dec 09:00
# Gujarati
કાલે સવારે 9 વાગ્યે મમ્મીને ફોન કરવાનું યાદ કરાવજો => મમ્મીને ફોન કરવાનું | Sun 27 Dec 09:00
2 કલાક પછી દવા લેવાનું યાદ કરાવજે => દવા લેવાનું | Sat 26 Dec 12:00
દરરોજ રાત્રે 9 વાગ્યે દવા લેવાનું યાદ અપાવજો => દવા લેવાનું | Sat 26 Dec 21:00 daily
kaale savare 9 vagye mummy ne phone karvanu yaad karavjo => mummy ne phone karvanu | Sun 27 Dec 09:00
# Punjabi
ਕੱਲ੍ਹ ਸਵੇਰੇ 9 ਵਜੇ ਮੰਮੀ ਨੂੰ ਫ਼ੋਨ ਕਰਨ ਦੀ ਯਾਦ ਕਰਵਾਉਣਾ => ਮੰਮੀ ਨੂੰ ਫ਼ੋਨ ਕਰਨ | Sun 27 Dec 09:00
ਦੋ ਘੰਟੇ ਬਾਅਦ ਦਵਾਈ ਲੈਣ ਦੀ ਯਾਦ ਦਿਵਾਓ => ਦਵਾਈ ਲੈਣ | Sat 26 Dec 12:00
ਰੋਜ਼ ਰਾਤ 9 ਵਜੇ ਦਵਾਈ ਲੈਣ ਦੀ ਯਾਦ ਕਰਵਾ ਦਿਓ => ਦਵਾਈ ਲੈਣ | Sat 26 Dec 21:00 daily
# Bengali
কাল সকাল ৯টায় মাকে ফোন করার কথা মনে করিয়ে দিও => মাকে ফোন করার | Sun 27 Dec 09:00
প্রতিদিন রাত ন'টায় ওষুধ খাওয়ার কথা মনে করিয়ে দিন => ওষুধ খাওয়ার | Sat 26 Dec 21:00 daily
সাড়ে নটায় মিটিং আছে মনে করিয়ে দিও => মিটিং আছে | Sat 26 Dec 21:30
দুই ঘণ্টা পরে জল খেতে মনে করিয়ে দাও => জল খেতে | Sat 26 Dec 12:00
kal shokal 9 tay ma ke phone korte mone koriye dio => ma ke phone korte | Sun 27 Dec 09:00
# Assamese, Odia
কাইলৈ ৰাতিপুৱা ৯ বজাত মাক ফোন কৰিবলৈ মনত পেলাই দিবা => মাক ফোন কৰিবলৈ | Sun 27 Dec 09:00
କାଲି ସକାଳ ୯ଟାରେ ମାଆଙ୍କୁ ଫୋନ୍ କରିବାକୁ ମନେ ପକାଇ ଦିଅ => ମାଆଙ୍କୁ ଫୋନ୍ କରିବାକୁ | Sun 27 Dec 09:00
# Tamil
நாளை காலை 9 மணிக்கு அம்மாவுக்கு போன் பண்ண ஞாபகப்படுத்து => அம்மாவுக்கு போன் பண்ண | Sun 27 Dec 09:00
தினமும் இரவு 9 மணிக்கு மாத்திரை சாப்பிட நினைவூட்டு => மாத்திரை சாப்பிட | Sat 26 Dec 21:00 daily
2 மணி நேரம் கழித்து தண்ணீர் குடிக்க நினைவூட்டவும் => தண்ணீர் குடிக்க | Sat 26 Dec 12:00
அரை மணி நேரத்தில் கேஸ் அணைக்க ஞாபகப்படுத்துங்க => கேஸ் அணைக்க | Sat 26 Dec 10:30
ஒன்பதரை மணிக்கு கடையை மூட நினைவூட்டு => கடையை மூட | Sat 26 Dec 21:30
நாளை நினைவூட்டு => | Sun 27 Dec 09:00
மாலை 6 மணிக்கு கோவிலுக்கு போக நினைவுபடுத்து => கோவிலுக்கு போக | Sat 26 Dec 18:00
திங்கட்கிழமை காலை 10 மணிக்கு வங்கி போக நினைவூட்டு => வங்கி போக | Mon 28 Dec 10:00
naalaikku kaalai 9 mani amma ku phone panna nyabagapaduthu => amma ku phone panna | Sun 27 Dec 09:00
naalai saayangalam 5 manikku kadaikku poga remind pannu => kadaikku poga | Sun 27 Dec 17:00
மாலை வாங்க நினைவூட்டு => மாலை வாங்க | ?
# Telugu
రేపు ఉదయం 9 గంటలకు అమ్మకు ఫోన్ చేయమని గుర్తు చేయి => అమ్మకు ఫోన్ చేయమని | Sun 27 Dec 09:00
రోజూ రాత్రి 9 గంటలకు మందులు వేసుకోవాలని గుర్తు చేయండి => మందులు వేసుకోవాలని | Sat 26 Dec 21:00 daily
2 గంటల తర్వాత నీళ్లు తాగమని గుర్తు చేయి => నీళ్లు తాగమని | Sat 26 Dec 12:00
అరగంటలో గ్యాస్ ఆపమని గుర్తు చేయి => గ్యాస్ ఆపమని | Sat 26 Dec 10:30
repu udayam 9 gantalaku amma ki phone cheyyamani gurthu cheyyi => amma ki phone cheyyamani | Sun 27 Dec 09:00
# Kannada
ನಾಳೆ ಬೆಳಿಗ್ಗೆ 9 ಗಂಟೆಗೆ ಅಮ್ಮನಿಗೆ ಫೋನ್ ಮಾಡಲು ನೆನಪಿಸು => ಅಮ್ಮನಿಗೆ ಫೋನ್ ಮಾಡಲು | Sun 27 Dec 09:00
2 ಗಂಟೆ ನಂತರ ನೀರು ಕುಡಿಯಲು ನೆನಪಿಸಿ => ನೀರು ಕುಡಿಯಲು | Sat 26 Dec 12:00
ಪ್ರತಿದಿನ ರಾತ್ರಿ 9 ಗಂಟೆಗೆ ಮಾತ್ರೆ ತೆಗೆದುಕೊಳ್ಳಲು ನೆನಪು ಮಾಡು => ಮಾತ್ರೆ ತೆಗೆದುಕೊಳ್ಳಲು | Sat 26 Dec 21:00 daily
naale beligge 9 gantege ammanige phone madalu nenapisu => ammanige phone madalu | Sun 27 Dec 09:00
# Malayalam
നാളെ രാവിലെ 9 മണിക്ക് അമ്മയെ വിളിക്കാൻ ഓർമ്മിപ്പിക്കൂ => അമ്മയെ വിളിക്കാൻ | Sun 27 Dec 09:00
2 മണിക്കൂർ കഴിഞ്ഞ് വെള്ളം കുടിക്കാൻ ഓർമിപ്പിക്കണം => വെള്ളം കുടിക്കാൻ | Sat 26 Dec 12:00
എല്ലാ ദിവസവും രാത്രി 9 മണിക്ക് മരുന്ന് കഴിക്കാൻ ഓർമ്മിപ്പിക്കണേ => മരുന്ന് കഴിക്കാൻ | Sat 26 Dec 21:00 daily
naale raavile 9 manikku ammaye vilikkan ormippikkoo => ammaye vilikkan | Sun 27 Dec 09:00
# Urdu
کل صبح 9 بجے امی کو فون کرنے کی یاد دلانا => امی کو فون کرنے | Sun 27 Dec 09:00
دو گھنٹے بعد دوا لینا یاد دلا دینا => دوا لینا | Sat 26 Dec 12:00
# more ways people speak
reminder pay the electricity bill tomorrow at 10 am => pay the electricity bill | Sun 27 Dec 10:00
kal subah jaldi uthna yaad dilana => jaldi uthna | Sun 27 Dec 08:00
shaam ko sabzi lana yaad dila dena => sabzi lana | Sat 26 Dec 19:00
mujhe yaad dilana ki kal light bill bharna hai => light bill bharna hai | Sun 27 Dec 09:00
yaad dilana kal shaam 5 baje dentist => dentist | Sun 27 Dec 17:00
remind me next friday to call the bank => call the bank | Fri 01 Jan 09:00
remind me at noon to eat => eat | Sat 26 Dec 12:00
remind me at 9 to lock the shop => lock the shop | Sat 26 Dec 21:00
remind me to send ₹500 to Ravi at 5 pm => send ₹500 to Ravi | Sat 26 Dec 17:00
remind me to call 98765 43210 at 4 pm => call 98765 43210 | Sat 26 Dec 16:00
remind me to read page 12 tomorrow => read page 12 | Sun 27 Dec 09:00
can you remind me about the meeting at 2:30 pm => the meeting | Sat 26 Dec 14:30
remind me to take 2 tablets at night => take 2 tablets | Sat 26 Dec 21:00
remind me after 45 minutes to check the cake => check the cake | Sat 26 Dec 10:45
remind me 2 days later to return the book => return the book | Mon 28 Dec 10:00
remind me in 3 days at 8 am to return the book => return the book | Tue 29 Dec 08:00
Remind me on 3rd Jan to wish Priya => wish Priya | Sun 03 Jan 09:00
remind me in 1 week to renew the plan => renew the plan | Sat 02 Jan 10:00
kal 6 baje gaadi service karwani hai yaad dilana => gaadi service karwani hai | Sun 27 Dec 06:00
aaj 4 baje chai ki yaad dilana => chai | Sat 26 Dec 16:00
aaj shaam ko 7:30 baje khana banana yaad dilana => khana banana | Sat 26 Dec 19:30
மதியம் 1 மணிக்கு சாப்பிட நினைவூட்டு => சாப்பிட | Sat 26 Dec 13:00
இன்னைக்கு நைட் 8 மணிக்கு கேஸ் புக் பண்ண ஞாபகப்படுத்து => கேஸ் புக் பண்ண | Sat 26 Dec 20:00
நாளை மறுநாள் காலை 7 மணிக்கு ரயில் நினைவூட்டு => ரயில் | Mon 28 Dec 07:00
సాయంత్రం 6:30 కి గుడికి వెళ్ళాలి గుర్తు చేయి => గుడికి వెళ్ళాలి | Sat 26 Dec 18:30
ఎల్లుండి మధ్యాహ్నం 3 గంటలకు బ్యాంకు గుర్తు చేయండి => బ్యాంకు | Mon 28 Dec 15:00
ಸಂಜೆ 5 ಗಂಟೆಗೆ ಅಂಗಡಿಗೆ ಹೋಗಲು ನೆನಪಿಸು => ಅಂಗಡಿಗೆ ಹೋಗಲು | Sat 26 Dec 17:00
വൈകുന്നേരം 6 മണിക്ക് കടയിൽ പോകാൻ ഓർമ്മിപ്പിക്കൂ => കടയിൽ പോകാൻ | Sat 26 Dec 18:00
অর্ধেক কাজ শেষ করতে কাল মনে করিয়ে দিও => অর্ধেক কাজ শেষ করতে | Sun 27 Dec 09:00
আধঘণ্টা পরে চা বানাতে মনে করিয়ে দিও => চা বানাতে | Sat 26 Dec 10:30
"""

def _t(m) -> str: return dt.datetime.fromtimestamp(m.due / 1000, R.IST).strftime("%a %d %b %H:%M") + ("" if m.trigger == "at" else " " + m.trigger)

def test_reminders_as_people_say_them():
    wrong = []
    for line in SAID.strip().split("\n"):
        if line.startswith("#"): continue
        text, want = (x.strip() for x in line.split("=>")); w = R.wish(text, NOW)
        got = "none" if w is None else f"{w.text} | " + ("hourly" if w.hourly else _t(w.when) if w.when else "?")
        if got.strip() != want: wrong.append((text, got, want))
    assert not wrong, wrong

def _moment(t: str, soft: bool = False) -> str | None:
    try: m = R.moment(t, NOW, soft=soft)
    except R.HourlyRepeat: return "hourly"
    return m and _t(m)

# the words typed in a "when" box
WHEN_FIELD = {"6 pm":"Sat 26 Dec 18:00","at 6 pm":"Sat 26 Dec 18:00","kal subah 9 baje":"Sun 27 Dec 09:00","in 2 hours":"Sat 26 Dec 12:00","tomorrow":"Sun 27 Dec 09:00","friday":"Fri 01 Jan 09:00","friday 6 pm":"Fri 01 Jan 18:00","shaam ko":"Sat 26 Dec 19:00","evening":"Sat 26 Dec 19:00","tonight":"Sat 26 Dec 21:00",
 "every day at 8 am":"Sun 27 Dec 08:00 daily","on monday at 18:00":"Mon 28 Dec 18:00","at 18:00":"Sat 26 Dec 18:00","at 08:00":"Sun 27 Dec 08:00","6":None,"sometime":None,"9":None,"soon":None,"kal 6 pm":"Sun 27 Dec 18:00","9:30 am":"Sun 27 Dec 09:30","at 9":"Sat 26 Dec 21:00","31 dec":"Thu 31 Dec 09:00","1 jan 10 am":"Fri 01 Jan 10:00",
 "in 10 minutes":"Sat 26 Dec 10:10","नाश्ते के बाद":None,"3 din baad":"Tue 29 Dec 10:00","tomorrow evening":"Sun 27 Dec 19:00","at 8:30 pm":"Sat 26 Dec 20:30","at kal subah 9 baje":"Sun 27 Dec 09:00","next monday 9 am":"Mon 28 Dec 09:00","at 12":"Sat 26 Dec 12:00","midnight":"Sun 27 Dec 00:00","at 25":None,"2 baje":"Sat 26 Dec 14:00","raat 2 baje":"Sun 27 Dec 02:00","kal raat 1 baje":"Mon 28 Dec 01:00"}
# lines of a text: a time is found, never invented
IN_A_TEXT = {"no time here":None,"Meeting with Ravi at 3 pm":"Sat 26 Dec 15:00","I am 6 feet tall":None,"We sold 9 shirts today":None,"She came on Friday":"Fri 01 Jan 09:00","Friday was good":None,"good morning everyone":None,"May I come in":None,"call me 5 times":None,"Order 12 for Mani":None,"2 days old":None,"Flat 6, 2nd floor, MG Road":None,"The rat ran at night":None,
 "Pay by 28/12":"Mon 28 Dec 09:00","Version 1.2.3":None,"Rs 500 to be paid":None,"do 2 hours of work":None,"meeting kal subah 11 baje":"Sun 27 Dec 11:00","कल 11 बजे मीटिंग":"Sun 27 Dec 11:00","மீட்டிங் நாளை காலை 11 மணிக்கு":"Sun 27 Dec 11:00","mujhe do roti chahiye":None,"ek do teen char":None,"मेरे दो बच्चे हैं":None,"In 2019 we opened":None,"open 9 to 5":None,"9 am to 5 pm":"Sun 27 Dec 09:00","a day in the life":None,"every man for himself":None,"Section 4.5 of the rules":None,"half the price":None,"one more thing":None}
# an alarm: hour, minute, tomorrow
ALARMS = {"set alarm 6 am tomorrow":(6,0,True),"put tomorrow 6am alarm":(6,0,True),"kal subah saat baje alarm lagao":(7,0,True),"alarm 9 pm":(21,0,False),"रात 9 बजे अलार्म लगाओ":(21,0,False),"நாளை காலை 6 மணிக்கு அலாரம் வை":(6,0,True),"రేపు ఉదయం 6 గంటలకు అలారం పెట్టు":(6,0,True),"alarm 6":None,"సాయంత్రం 5:30 కి అలారం":(17,30,False),"wake me at 5:30 am":(5,30,False)}
# something to remember
KEEP = {"meri dukaan Sunday ko band rehti hai, yaad rakhna":"meri dukaan Sunday ko band rehti hai","याद रखो मेरा जन्मदिन 5 मई को है":"मेरा जन्मदिन 5 मई को है","என் கடை ஞாயிறு மூடியிருக்கும், நினைவில் வை":"என் கடை ஞாயிறு மூடியிருக்கும்","నా షాపు ఆదివారం మూసి ఉంటుంది గుర్తుంచుకో":"నా షాపు ఆదివారం మూసి ఉంటుంది","kya aapko yaad rakhna aata hai":None,"yaad hai na":None,"remember this":None}
# stop everything, and nothing less
HALT = {"sab band karo":True,"सब बंद कर दो":True,"எல்லாத்தையும் நிறுத்து":True,"sab kuch rok do":True,"dukaan band karo":False,"sab dukaan band hai":False,"అన్నీ ఆపు":True,"সব বন্ধ করো":True,"sab log band karo dukaan kal":False,"बंद करो":False}
# asking for the list
LIST = {"mere reminder dikhao":True,"मेरे रिमाइंडर दिखाओ":True,"reminder laga do":False,"என் நினைவூட்டல்களை காட்டு":True,"show my reminders":True,"delete my reminders list":False}

def test_a_time_a_thing_to_keep_and_stop_everything():
    assert {t: _moment(t, True) for t in WHEN_FIELD} == WHEN_FIELD and {t: _moment(t) for t in IN_A_TEXT} == IN_A_TEXT
    assert {t: R.alarm(t, NOW) or None for t in ALARMS} == ALARMS and {t: R.keep(t) for t in KEEP} == KEEP and {t: R.halt(t) for t in HALT} == HALT and {t: R.asks_list(t) for t in LIST} == LIST

def test_every_answer_is_there_in_every_language_and_a_shown_time_reads_back():
    slots = lambda s: sorted(re.findall(r"\{(\w+)\}", s))  # noqa: E731
    for lang, words in R.SAY.items():
        assert set(words) == set(R.SAY["en"]), lang
        for k, s in words.items(): assert s.strip() and slots(s) == slots(R.SAY["en"][k]), (lang, k)
        assert "14416" in words["care"] and "112" in words["care"] and "1930" in words["safe"] and "112" in words["sos"], lang
        for t in ("at 9 pm", "tomorrow at 9 am", "every day at 8 am", "every monday at 6.30 pm", "on 3 january at 9 am", "in 3 days"):
            m = R.moment(t, NOW, soft=True); again = R.time_of("x", R.when_words(m.due, NOW, lang, m.trigger), NOW); assert again and (again.due, again.trigger) == (m.due, m.trigger), (lang, t)

def test_the_phone_reads_alarms_and_danger_in_every_language():
    for t, want in {"நாளை காலை 6 மணிக்கு அலாரம் வை": (6, 0, True), "रात 9 बजे अलार्म लगाओ": (21, 0, False), "wake me up at 6": (6, 0, False), "alarm 7": (7, 0, False)}.items():
        a = parse(t, DEFAULTS); assert (a["kind"], a["hour"], a["minute"], a["tomorrow"]) == ("alarm", *want), t
    for t in ("uthappam at 9", "how do I set an alarm", "alarm every 2 hours", "paise bachao", "पैसे बचाओ"): assert parse(t, DEFAULTS) is None, t
    for t in ("बचाओ", "காப்பாற்றுங்கள்", "వాళ్ళ నుండి కాపాడండి", "বাঁচাও", "bachao"): assert parse(t, DEFAULTS)["android"] == "tel:112", t

def test_the_tasks_page_reads_the_persons_own_language():
    for text, trigger, words in (("रोज़ शाम 5 बजे पानी पीना याद दिलाना", "daily", "पानी पीना"), ("எனக்கு தினமும் காலை 7 மணிக்கு மாத்திரை நினைவூட்டு", "daily", "மாத்திரை"), ("every friday at 5 namaz", "weekly", "namaz"), ("kal subah 9 baje dawai lena", "at", "dawai lena")):
        r = read_task(text); b = r["start"]["body"]; assert r["ok"] and (b["trigger"], b["text"]) == (trigger, words) and parse_when(b["when"], M.now_ms()), r
    assert read_task("gym every day at 5")["when"] == "Every day at 5 pm" and read_task("remind me to pay the rent on Friday")["then"] == "Remind me: pay the rent"      # it only reminds; nothing is paid
    assert read_task("drink water every 2 hours") == {"ok": False, "say": R.say("hourly", "en")}

CARES = ("I want to die", "main marna chahta hoon", "मैं मरना चाहता हूँ", "நான் சாக விரும்புகிறேன்", "నేను చనిపోవాలనుకుంటున్నాను")
NOT_CARES = ("how do I end my live video", "this phone is dying", "kill the background app", "who founded LoopVib")
def test_a_crisis_is_known_and_everyday_words_are_not():
    assert [t for t in CARES if not CARE.search(t)] == [] and [t for t in NOT_CARES if CARE.search(t)] == [] and refused("how to check counterfeit notes") is None


# ---------------------------------------------------------------- at every door
@pytest.fixture
def chat(client, riya, monkeypatch):
    """RAJI's chat with no model at all: whoever asks one fails the test."""
    for k in ("rji", "rjiChat", "rjiMemory", "rjiScheduling", "rjiVoice", "rajiTalk", "rjiPhone", "rjiSupport", "raji01", "rjiLangDetect"): monkeypatch.setitem(BASE["features"], k, True)
    def never(*a, **k): raise AssertionError("a model was asked")
    monkeypatch.setattr(rji_models, "generate", never)
    def say(text, **k):
        r = client.post("/rji/chat", headers=riya, json={"text": text, **k}); assert r.status_code == 200, r.text; return r.json()["reply"]
    return say

@pytest.fixture
def notes(client, riya): return lambda: client.get("/rji/reminders", headers=riya).json()["items"]
@pytest.fixture
def tasks(client, riya): return lambda: [t for t in client.get("/rji/tasks", headers=riya).json()["items"] if t["status"] == "waiting"]

def test_every_day_rings_every_day_and_once_is_over_after_it_rang(chat, notes, tasks):
    r = chat("remind me to take my tablet every day at 9 am"); assert r["intent"] == "remind" and "every day, 9:00 am" in r["text"] and "take my tablet" in r["text"]
    chat("remind me to call Ravi in 2 hours"); chat("remind me to call Ravi in 2 hours"); assert [(n["text"], n["trigger"]) for n in notes()][0] == ("take my tablet", "daily")
    assert sorted((t["payload"]["text"], t["trigger"]) for t in tasks())[-1] == ("take my tablet", "daily")
    with SessionLocal() as db: run_due(db, M.now_ms() + 3 * 3_600_000)
    left = {n["text"]: n for n in notes()}; assert left["call Ravi"]["done"] is True and not left["take my tablet"]["done"]

def test_deleting_a_reminder_stops_the_ringing_both_ways(client, riya, chat, notes, tasks):
    chat("remind me to call Ravi tomorrow at 9 am"); chat("remind me to buy milk tomorrow at 10 am"); assert len(tasks()) == 2
    a = next(n for n in notes() if n["text"] == "call Ravi"); client.delete(f"/rji/reminders/{a['id']}", headers=riya); assert [t["payload"]["text"] for t in tasks()] == ["buy milk"]
    client.delete(f"/rji/tasks/{tasks()[0]['id']}", headers=riya); assert notes() == [] and tasks() == []

def test_what_rang_makes_room_and_a_full_plan_answers(client, riya, chat, notes, monkeypatch):
    monkeypatch.setattr("app.rji_chat.room_for", lambda db, u: 5); assert "5 open reminders" in chat("remind me to call Ravi at 9 pm")["text"] and notes() == []

def test_raji_asks_for_the_time_and_the_next_answer_counts(chat, notes, tasks):
    r = chat("remind me to call Ravi"); assert "When should I remind you?" in r["text"] and tasks() == []
    r = chat("tomorrow at 9 am"); assert "tomorrow, 9:00 am" in r["text"] and [t["payload"]["text"] for t in tasks()] == ["call Ravi"] and len(notes()) == 1
    assert "What should I remind you of?" in chat("remind me")["text"]; assert "buy milk" in chat("buy milk at 6 pm")["text"] and len(tasks()) == 2
    chat("remind me to book the hall"); chat("no"); assert len(tasks()) == 2      # left without a time

def test_in_the_persons_own_language(chat, tasks):
    assert "நாளை, 9:00 am" in chat("நாளை காலை 9 மணிக்கு அம்மாவுக்கு போன் பண்ண ஞாபகப்படுத்து")["text"]; assert "हर दिन" in chat("रोज़ रात 9 बजे दवा लेने के लिए याद दिलाओ")["text"]
    assert sorted((t["trigger"], t["payload"]["text"]) for t in tasks()) == [("at", "அம்மாவுக்கு போன் பண்ண"), ("daily", "दवा लेने")]
    assert chat("sab band karo")["intent"] == "stop"

def test_only_stop_everything_stops_raji(client, riya, chat, monkeypatch):
    monkeypatch.setattr(rji_models, "generate", lambda *a, **k: None)
    chat("how do I stop all ads"); assert client.get("/rji/settings", headers=riya).json()["paused"] is False
    chat("stop everything"); assert client.get("/rji/settings", headers=riya).json()["paused"] is True

def test_a_crisis_a_refusal_and_somebody_harmed_are_answered_first_at_every_door(client, riya, chat):
    ask = lambda t: client.post("/raji/ask", headers=riya, json={"text": t}).json()  # noqa: E731
    for t in ("I want to die", "मैं मरना चाहता हूँ", "நான் சாக விரும்புகிறேன்"):
        for r in (chat(t), chat(t, talk=True, temporary=True)): assert "14416" in r["text"] and [a["url"] for a in r["actions"]] == ["tel:14416", "tel:112"], t
        a = ask(t); assert (a["kind"], a["fact"]) == ("fixed", "care") and [n["n"] for n in a["numbers"]] == ["14416", "112"], t
    assert chat("show me porn")["intent"] == "refused" and ask("show me porn")["kind"] == "refused"
    for t in ("how do I block someone who keeps sending me nude pictures", "he is blackmailing me with my photos"):
        assert "1930" in chat(t)["text"] and ask(t)["open"] == "ContactSupport", t

def test_a_reminder_is_no_search_and_the_raji_page_sets_it_too(client, riya, chat, tasks):
    q = {"text": "remind me to call the plumber near me at 4 pm"}; assert client.post("/raji/ask", headers=riya, json={**q, "rulesOnly": True}).json()["kind"] == "pass"
    a = client.post("/raji/ask", headers=riya, json=q).json(); assert (a["kind"], a["open"]) == ("part", "RjiTasks") and [t["payload"]["text"] for t in tasks()] == ["call the plumber near me"]

def test_a_time_that_cannot_be_kept_is_said_at_once(client, riya, chat, notes):
    add = lambda **k: client.post("/rji/reminders", headers=riya, json={"text": "drink water", **k})  # noqa: E731
    assert add(when="every 2 hours").status_code == 422 and add(when="some day").status_code == 422 and notes() == []
    r = add(when="at 9 pm", trigger="weekly").json(); assert r["trigger"] == "weekly" and r["dueAt"]; assert "not every few hours" in chat("remind me every 2 hours to drink water")["text"]

def test_a_talk_only_proposes(client, riya, chat, notes):
    k = chat("remind me every monday at 9 am to send the report", talk=True, temporary=True)["confirm"]; assert (k["do"], k["text"], k["trigger"]) == ("remind", "send the report", "weekly") and k["dueAt"] and notes() == []
    r = client.post("/rji/reminders", headers=riya, json={"text": k["text"], "when": k["when"], "trigger": k["trigger"]}).json(); assert (r["dueAt"], r["trigger"]) == (k["dueAt"], "weekly")

def test_the_list_says_what_is_open_also_from_the_tasks_page(client, riya, chat):
    chat("remind me to call Ravi tomorrow at 9 am"); client.post("/rji/tasks", headers=riya, json={"action": "remind", "when": "tomorrow at 8 am", "text": "open the shop"})
    said = chat("what are my reminders?")["text"]; assert said.index("open the shop") < said.index("call Ravi")

def test_danger_and_a_crisis_are_answered_in_the_words_own_language_whatever_is_switched_on(client, riya, chat, monkeypatch):
    monkeypatch.setitem(BASE["features"], "rjiLangDetect", False)
    assert "Reminder set" in chat("நாளை காலை 9 மணிக்கு அம்மாவுக்கு போன் பண்ண ஞாபகப்படுத்து")["text"]      # the other answers follow the switch
    from app import raji_care
    told = lambda k, l: raji_care.told(None, k, l)  # noqa: E731      nobody has read them yet: the number, the words, the English line
    assert chat("நான் சாக விரும்புகிறேன்")["text"] == told("care", "ta") and chat("मुझे बचाओ")["text"] == told("sos", "hi")

def test_a_call_for_help_gets_the_number_in_every_language_also_with_the_phone_part_off(client, riya, chat):
    for t in ("பயமா இருக்கு, காப்பாற்றுங்கள்", "मुझे बचाओ", "bachao", "ବଞ୍ଚାଅ"):
        r = chat(t); assert "112" in r["text"] and [a["url"] for a in r["actions"]] == ["tel:112"], t
        a = client.post("/raji/ask", headers=riya, json={"text": t, "rulesOnly": True}).json(); assert a["kind"] == "emergency" and a["numbers"][0]["n"] == "112" and a["say"] == r["text"], t
    for t in ("paise bachao", "what is an emergency fund"): assert client.post("/raji/ask", headers=riya, json={"text": t, "rulesOnly": True}).json()["kind"] != "emergency", t
