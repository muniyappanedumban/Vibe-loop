"""What a person says to RAJI in their own words, read by rule: a time, "remind me", "remember", "stop everything" (owner 26 Dec: RAJI has to answer every Indian user).
English and the 12 Indian languages of rji_lang.LANGS, in their own letters or in Latin letters, mixed as people speak ("kal subah 9 baje").
No model, no network, nothing stored; the work grows with the number of words only.

  moment(text, now)   the time in a sentence: when, whether it repeats, the words that made it and the rest. rji_auto.parse_when, raji_parts.read_task and the phone's alarm read it
  wish(text, now)     "remind me …": what, and its moment. None when no reminder is asked for (a question, "don't remind me", "this song reminds me of …")
  keep(text)          "remember …" where the word stands at the end, as Indian languages say it
  halt(text)          "stop everything"            no(text)   "no", "leave it", "rehne do"            question(text)   it asks something
  asks_list(text)     "show my reminders"          alarm(text, now)   the hour of an alarm; None when no alarm is asked for
  time_of(text, when, now)   the time of a reminder whose time was given in its own field
  when_words, say     the time and RAJI's short answers in the person's language: RAJI always says back what it understood, so a wrong guess is seen at once

The words were written by the team, not by a translator: /admin/rji/languages shows a language as unchecked until a named person ticks it, and `onlyChecked` there makes RAJI answer in English.
Careful with \\b and \\w here: they break an Indian word at its vowel signs, so words are always compared whole."""
import datetime as dt
import re, unicodedata
from functools import lru_cache
from typing import NamedTuple

IST = dt.timezone(dt.timedelta(hours=5, minutes=30))
MIN, HOUR, DAY = 60_000, 3_600_000, 86_400_000
PART_HOUR = {"morning": 8, "afternoon": 14, "evening": 19, "night": 21}      # when only the part of the day was said
FITS = {"morning": range(4, 13), "afternoon": (12, 1, 2, 3, 4), "evening": range(4, 9), "night": (7, 8, 9, 10, 11, 12)}      # "subah 9" is a time, "subah 2 goli" is two tablets

# ---------------------------------------------------------------- the words. "*" at the end: every word that begins so (Indian words change their endings)
NUMBERS = {
    1: "one a an ek एक એક ਇੱਕ ਇਕ এক ଏକ ଗୋଟେ onru onnu ondru oru ஒன்று ஒண்ணு ஒரு okati oka ఒకటి ఒక ఒంటి ondu ಒಂದು ഒന്ന് ഒരു ایک",
    2: "two do दो don दोन be બે ਦੋ dui দুই দু দুটো ଦୁଇ rendu irandu இரண்டு ரெண்டு రెండు eradu ಎರಡು randu രണ്ട് دو",
    3: "three teen tin तीन tran ત્રણ ਤਿੰਨ তিন তিনি ତିନି moonu moondru mundru மூன்று மூணு moodu mudu మూడు mooru muru ಮೂರು moonnu മൂന്ന് تین",
    4: "four char chaar चार ચાર ਚਾਰ চার চাৰি ଚାରି naalu nalu naangu நான்கு நாலு naalugu nalugu నాలుగు naalku nalku ನಾಲ್ಕು നാല് چار",
    5: "five paanch panch पांच पाच pach paach પાંચ panj ਪੰਜ পাঁচ পাচ ପାଞ୍ଚ anju ainthu aindhu ஐந்து அஞ்சு aidu ఐదు ಐದು anchu അഞ്ച് پانچ",
    6: "six chhe chhah chah cheh chhay छह छः छे छै छ: saha sahaa सहा chha છ ਛੇ ছয় ছ ଛଅ aaru aru ஆறு ఆరు ಆರು ആറ് چھ چھے",
    7: "seven saat sat सात સાત satt ਸੱਤ সাত ସାତ ezhu yezhu elu yelu ஏழு edu yedu ఏడు ಏಳು ഏഴ് سات",
    8: "eight aath ath आठ આઠ atth ਅੱਠ আট আঠ ଆଠ ettu எட்டு enimidi ఎనిమిది entu ಎಂಟು എട്ട് آٹھ",
    9: "nine nau नौ nav naw नऊ નવ ਨੌਂ ਨੌ নয় ন ନଅ onbathu ombathu onpathu ombadhu ஒன்பது ஒம்பது tommidi thommidi తొమ్మిది ombattu ಒಂಬತ್ತು ഒമ്പത് ഒൻപത് نو",
    10: "ten das दस daha दहा દસ ਦਸ dosh দশ দহ ଦଶ pathu paththu பத்து padi పది hattu ಹತ್ತು പത്ത് دس",
    11: "eleven gyarah gyaarah ग्यारह akra akraa अकरा agiyar અગિયાર giaran ਗਿਆਰਾਂ egaro এগারো এঘাৰ ଏଗାର pathinonnu pathinondru பதினொன்று பதினொரு பதினோரு padakondu పదకొండు hannondu ಹನ್ನೊಂದು പതിനൊന്ന് گیارہ",
    12: "twelve barah baarah बारह bara baara बारा baar બાર ਬਾਰਾਂ baro বারো বাৰ ବାର pannendu pannirendu பன்னிரண்டு பன்னெண்டு పన్నెండు hanneradu ಹನ್ನೆರಡು panthrandu panthrendu പന്ത്രണ്ട് بارہ",
    15: "fifteen pandrah pandhra पंद्रह पन्द्रह पंधरा પંદર ਪੰਦਰਾਂ পনেরো পোন্ধৰ ପନ୍ଦର பதினைந்து பதினஞ்சு పదిహేను ಹದಿನೈದು പതിനഞ്ച് پندرہ",
    20: "twenty bees बीस वीस વીસ ਵੀਹ বিশ কুড়ি ବିଶ କୋଡ଼ିଏ இருபது ఇరవై ಇಪ್ಪತ್ತು ഇരുപത് بیس", 30: "thirty tees तीस ત્રીસ ਤੀਹ ত্রিশ তিরিশ ତିରିଶ முப்பது ముప్పై ಮೂವತ್ತು മുപ്പത് تیس",
    1.5: "dedh derh डेढ deed दीड dodh દોઢ ਡੇਢ দেড় ଦେଢ ڈیڑھ ஒன்றரை ஒண்ணரை ఒకటిన్నర ఒంటిగంటన్నర ಒಂದೂವರೆ ಒಂದುವರೆ ഒന്നര", 2.5: "dhai dhaai adhai ढाई अढाई adich अडीच adhi અઢી ਢਾਈ আড়াই ଅଢେଇ ڈھائی இரண்டரை ரெண்டரை రెండున్నర ಎರಡೂವರೆ ಎರಡುವರೆ രണ്ടര",
    3.5: "மூன்றரை மூணரை మూడున్నర ಮೂರೂವರೆ ಮೂರುವರೆ മൂന്നര", 4.5: "நான்கரை நாலரை నాలుగున్నర ನಾಲ್ಕೂವರೆ ನಾಲ್ಕುವರೆ നാലര", 5.5: "ஐந்தரை அஞ்சரை ఐదున్నర ಐದೂವರೆ ಐದುವರೆ അഞ്ചര",
    6.5: "ஆறரை ఆరున్నర ಆರೂವರೆ ಆರುವರೆ ആറര", 7.5: "ஏழரை ఏడున్నర ಏಳೂವರೆ ಏಳುವರೆ ഏഴര", 8.5: "எட்டரை ఎనిమిదిన్నర ಎಂಟೂವರೆ ಎಂಟುವರೆ എട്ടര", 9.5: "ஒன்பதரை ஒம்பதரை తొమ్మిదిన్నర ಒಂಬತ್ತೂವರೆ ಒಂಬತ್ತುವರೆ ഒമ്പതര ഒൻപതര",
    10.5: "பத்தரை పదిన్నర ಹತ್ತೂವರೆ ಹತ್ತುವರೆ പത്തര", 11.5: "பதினொன்றரை பதினொண்ணரை పదకొండున్నర ಹನ್ನೊಂದೂವರೆ ಹನ್ನೊಂದುವರೆ പതിനൊന്നര", 12.5: "பன்னிரண்டரை பன்னெண்டரை పన్నెండున్నర ಹನ್ನೆರಡೂವರೆ ಹನ್ನೆರಡುವರೆ പന്ത്രണ്ടര"}
ADD = {0.5: "saadhe sadhe sarhe साढे saade साडे sada saada સાડા ਸਾਢੇ সাড়ে চাৰে ସାଢେ ساڑھے", 0.25: "sava sawa savva सवा सव्वा સવા ਸਵਾ সওয়া সোয়া ସୱା سوا", -0.25: "paune pauney पौने पावणे पाऊणे પોણા ਪੌਣੇ পৌনে ପୌନେ پونے"}
HALF = "half aadhe aadha adhe adha आधे आधा आधी ardhya ardha अर्ध्या अर्धा adadha અડધા અડધો અડધી ਅੱਧੇ ਅੱਧਾ aadh আধ আধা ଅଧ ଅଧା arai அரை ara అర ಅರ್ಧ അര آدھے آدھا"
UNITS = {
    "min": "min mins minute* minat* minit* mint मिनट* मिनिट* मिन्ट* મિનિટ* મિનટ* ਮਿੰਟ* ਮਿਨਟ* মিনিট* ମିନିଟ* மினிட்* நிமிட* நிமிஷ* nimida* nimisha* nimish* nimusha* నిమిష* నిముష* ನಿಮಿಷ* മിനിറ്റ* മിനിട്ട* മിനുട്ട* നിമിഷ* منٹ*",
    "hour": "hour hours hr hrs ghant* घंट* घण्ट* घन्ट* taas taasa* tasa* तास* kalak* kalaak* કલાક* ਘੰਟ* ghont* ঘণ্ট* ঘন্ট* ଘଣ୍ଟ* gant* gante* గంట* ಗಂಟ* ಘಂಟ* manikkoor* manikkur* മണിക്കൂ* گھنٹ* மணிநேர* neram nerathil* nerathula*",
    "day": "day days din dino dinon दिन* divas* दिवस* દિવસ* ਦਿਨ* দিন* ଦିନ* naal* நாள்* நாட்கள்* நாளில்* roju* rojul* రోజు* రోజుల* dina* ದಿನ* divasam* ദിവസ* دن* دنوں",
    "week": "week weeks hafte* hafta* haphta* हफ्त* हफत* सप्ताह* athavd* aathvad* आठवड* athvadi* અઠવાડિ* ਹਫਤ* soptah* সপ্তাহ* ସପ୍ତାହ* vaaram* vaarathil* வார* వారా* వారం* ವಾರ* aazhcha* ആഴ്ച* ہفت*"}
AFTER = ("baad baadh bad mein me mai main andar bheetar nantar nantara pachi pachhi pachee ma vich vichch pore por poré moddhe kazhichu kalichu kazhithu kalithu piragu kazhinju kazhinjal kazhinjittu sesham tarvata tarvatha tharvatha taruvata lo "
         "later बाद में मे अंदर अन्दर भीतर नंतर नंतरने पछि પછી માં બાદ અંદર ਬਾਅਦ ਵਿੱਚ ਵਿਚ ਅੰਦਰ পরে পর মধ্যে বাদে পিছত ভিতৰত পাছত ପରେ ପର ମଧ୍ୟରେ ଭିତରେ கழித்து கழிச்சு பிறகு அப்புறம் உள்ளே తర్వాత తరువాత తరవాత లోపల లో ನಂತರ ಬಿಟ್ಟು ಒಳಗೆ ಬಳಿಕ ಆದಮೇಲೆ കഴിഞ്ഞ്* കഴിഞ്ഞാൽ കഴിഞ്ഞിട്ട് ശേഷം ഉള്ളിൽ بعد میں اندر")
IN_IT = ("ात", "ांनी", "ाने", "ानंतर", "ांनंतर", "માં", "ਾਂ", "ৰ", "ଟାରେ", "ରେ", "த்தில்", "த்துல", "த்துக்குள்", "த்திற்குள்", "களில்", "ల్లో", "లలో", "లో", "దలో", "ದಲ್ಲಿ", "ಯಲ್ಲಿ", "ಗಳಲ್ಲಿ", "ಯೊಳಗೆ", "റിൽ", "റ്റിൽ", "ട്ടിൽ", "ള്ളിൽ", "ത്തിൽ", "lo", "alli", "ril", "til", "thil", "thula", "sat", "tasat", "sani", "tasani", "tani")      # the unit's own ending already says "in"
IN = "in after within"
OF = "ke ka के का ਦੇ ਦਾ ના ની র এর ର کے کا"      # "2 ghante ke baad"
CLOCK = ("oclock o'clock clock baje baj bajey bajkar बजे* बजकर vaje vajta vajata wajta वाजता वाजत* vagye vaagye vage vagya વાગ્ય* વાગે ਵਜੇ* ਵੱਜੇ ta tay টা টায় টার টে টেয় টো টোয় টায়ে বাজে বজাত বজা bojat bajat ଟା ଟାରେ ଟାବେଳେ ଟାବେଳକୁ ବେଳେ "
         "mani manikku manikki maniku manikk manikkul மணி மணிக்கு* மணிக்குள் மணிக்கெல்லாம் gantalaku gantalaki gantaku gantaki గంటలకు గంటకు గంటలకి గంటకి గంటలకల్లా గంటలలోపు కి కు gantege gantegalige ಗಂಟೆಗೆ ಗಂಟೆ ಗಂಟೆಯೊಳಗೆ ಘಂಟೆಗೆ മണിക്ക്* മണി മണിയ്ക്ക് بجے بجکر")
SPAN = "நேர* neram nerathil* nerathula* neraththil* நேரம்"      # மணி + நேரம்: hours, not o'clock
PARTS = {
    "morning": "morning mornings subah* subeh subha suba सुबह* सवेरे* सबेरे* saver* sawer* sakal* सकाळ* सकाल* pahat* पहाट* savar* સવાર* ਸਵੇਰ* shokal* sokal* sokaal* bhor bhore সকাল* ভোর* ৰাতিপুৱা* পুৱা ସକାଳ* ସକାଳେ kaalai* kalaiyil* kaalaila காலை* காலைல விடியற்காலை* udayam* udayan* podduna* poddhuna* ఉదయ* పొద్దున* belagge* belige* beligge* bellige* bellagge* ಬೆಳಗ್ಗೆ* ಬೆಳಿಗ್ಗೆ* ಬೆಳಗಿನ* raavile* ravile* kaalathu രാവിലെ* കാലത്ത് صبح* سویرے",
    "afternoon": "afternoon afternoons dopahar* dopehar* dophar* dupahar* दोपहर* dupari* duparchya दुपार* bapor* બપોર* dupehr* dupahir* ਦੁਪਹਿਰ* dupur* দুপুর* দুপৰীয়া bikal* bikel* বিকাল* বিকেল* আবেলি ଦ୍ୱିପହର* ଖରାବେଳ* ଅପରାହ୍ନ* mathiyam* madhiyam* madhiam* மதிய* மத்தியான* பிற்பகல்* madhyahn* మధ్యాహ్న* ಮಧ್ಯಾಹ್ನ* uchakk* uchaykk* ഉച്ച* دوپہر*",
    "evening": "evening evenings shaam* sham shaamko शाम* sandhyakal* sanjhakal* संध्याकाळ* सायंकाळ* saanj* sanj* સાંજ* ਸ਼ਾਮ* shondhya* sondhya* sandhya* সন্ধ্যা* সন্ধে* সন্ধ্যে* গধূলি* সন্ধিয়া ସନ୍ଧ୍ୟା* ସଞ୍ଜ* maalai* maalaiyil* saayangalam* saayandhram* saayantharam* மாலை* சாயங்கால* சாயந்திர* சாய்ங்கால* sayantra* saayantra* సాయంత్ర* sanje* ಸಂಜೆ* ಸಾಯಂಕಾಲ* vaikunner* vaikitt* vaikeett* വൈകുന്നേര* വൈകീട്ട്* വൈകിട്ട്* സന്ധ്യ* شام*",
    "night": "night nights raat raatko raath ratko raati raatri* ratri* raatre raate रात* रात्र* રાત* રાત્ર* ਰਾਤ* রাত* ৰাতি নিশা ରାତି* iravu* iravil* raathiri* rathiri* இரவு* இரவில்* ராத்திரி* நைட்* రాత్రి* ರಾತ್ರಿ* rathri* raathri* രാത്രി* رات*"}
DAYS = {
    0: "today aaj aj ajj aaje आज આજે આજ ਅੱਜ আজ আজকে আজি ଆଜି indru inniku innaikku innaiku இன்று இன்னைக்கு* இன்னிக்கு* eeroju eroju ivala ivvala ఈరోజు* ఇవాళ* నేడు ivattu ಇಂದು ಇವತ್ತು ഇന്ന് ഇന്നു آج",
    1: "tomorrow tmrw tmr tomorow tommorow kal kall kalko kalke कल udya udyaa उद्या* kaale avtikal* aavtikal* આવતીકાલ* કાલે કાલ kalh ਕੱਲ੍ਹ ਕੱਲ ਭਲਕੇ bhalke agamikal* aagamikal* কাল কালকে আগামীকাল* কাইলৈ* কালিলৈ ଆସନ୍ତାକାଲି କାଲି naalai naalaiku naalaikku nalai nalaiku nalaikku naalaikki நாளை நாளைக்கு* நாளைக்கே repu repe రేపు* naale naaley naalege ನಾಳೆ* naalae naaleye നാളെ* کل",
    2: "parso parson parsoo parsoon परसों परसो parva parvaa परवा* paramdivas* પરમદિવસ* પરમદિવસે ਪਰਸੋਂ* porshu parshu পরশু* পৰহি* ପଅରଦିନ naalanniku* nalanniku* நாளைமறுநாள்* நாளன்னைக்கு* நாளன்னிக்கு* நாளன்று ellundi* ఎల్లుండి* naadiddu nadiddu ನಾಡಿದ್ದು* mattannal* mattanaal* മറ്റന്നാൾ* മറ്റന്നാള് پرسوں"}
DAILY = ("daily everyday nightly roz roze rozana rozaana roj rojana rozz रोज* रोजाना दररोज* darroj darroz प्रतिदिन दैनिक दैनंदिन રોજ* દરરોજ* પ્રતિદિન ਰੋਜ* ਰੋਜਾਨਾ ਹਰਰੋਜ রোজ রোজই প্রতিদিন* প্ৰতিদিন* সদায় pratidin* protidin* ପ୍ରତିଦିନ* ସବୁଦିନ* ନିତି "
         "dinamum dhinamum thinamum dinamdorum தினமும் தினம் தினசரி தினந்தோறும் நாள்தோறும் டெய்லி pratiroju* prathiroju* రోజూ ప్రతిరోజు* ప్రతిరోజూ ప్రతిదినం నిత్యం రోజువారీ pratidina* prathidina* dinaalu dinalu ಪ್ರತಿದಿನ* ದಿನಾ ದಿನಾಲೂ ದಿನವೂ ದಿನನಿತ್ಯ* ನಿತ್ಯ* divasavum divasena ennum ദിവസവും ദിവസേന എന്നും നിത്യവും ദിനവും روز روزانہ ہرروز")
EVERY = "every each har hr prati prathi proti pratyek protyek dar ovvoru ovoru ella हर प्रति प्रत्येक दर ਹਰ દર દરેક প্রতি প্রত্যেক প্ৰতি ପ୍ରତି ପ୍ରତ୍ୟେକ ସବୁ ஒவ்வொரு ప్రతి ಪ್ರತಿ എല്ലാ ഓരോ ہر"
WEEKDAYS = (
    "monday mondays somvar* somwar* sombar* shombar* सोमवार* સોમવાર* ਸੋਮਵਾਰ* সোমবার* সোমবাৰ* ସୋମବାର* thingatk* thingalk* திங்கட்கிழமை* திங்கள்கிழமை* திங்கக்கிழமை* somavar* సోమవార* ಸೋಮವಾರ* thinkalazhch* thingalazhch* തിങ്കളാഴ്ച* سوموار",
    "tuesday tuesdays mangalvar* mangalwar* mangalbar* mongolbar* मंगलवार* मंगळवार* મંગળવાર* ਮੰਗਲਵਾਰ* মঙ্গলবার* মঙলবাৰ* মঙ্গলবাৰ* ମଙ୍ଗଳବାର* sevvaik* செவ்வாய்க்கிழமை* செவ்வாய்கிழமை* mangalavar* మంగళవార* ಮಂಗಳವಾರ* chovvazhch* chowazhch* ചൊവ്വാഴ്ച* منگل منگلوار",
    "wednesday wednesdays budhvar* budhwar* budhbar* बुधवार* બુધવાર* ਬੁੱਧਵਾਰ* ਬੁਧਵਾਰ* বুধবার* বুধবাৰ* ବୁଧବାର* budhank* புதன்கிழமை* budhavar* బుధవార* ಬುಧವಾರ* budhanazhch* ബുധനാഴ്ച* بدھ",
    "thursday thursdays guruvar* guruwar* gurubar* veervar* brihaspativar* brihospotibar* गुरुवार* वीरवार* बृहस्पतिवार* ગુરુવાર* ਵੀਰਵਾਰ* বৃহস্পতিবার* বৃহস্পতিবাৰ* ଗୁରୁବାର* viyazhak* vyazhak* வியாழக்கிழமை* வியாழன்கிழமை* guruvaar* గురువార* ಗುರುವಾರ* vyazhazhch* വ്യാഴാഴ്ച* جمعرات",
    "friday fridays shukravar* shukrawar* shukrabar* शुक्रवार* શુક્રવાર* ਸ਼ੁੱਕਰਵਾਰ* ਸ਼ੁਕਰਵਾਰ* শুক্রবার* শুকুৰবাৰ* শুক্ৰবাৰ* ଶୁକ୍ରବାର* vellik* வெள்ளிக்கிழமை* sukravar* శుక్రవార* ಶುಕ್ರವಾರ* velliyazhch* വെള്ളിയാഴ്ച* جمعہ",
    "saturday saturdays shanivar* shaniwar* shonibar* शनिवार* શનિવાર* ਸ਼ਨੀਵਾਰ* ਸ਼ਨਿੱਚਰਵਾਰ* শনিবার* শনিবাৰ* ଶନିବାର* sanik* சனிக்கிழமை* sanivar* శనివార* ಶನಿವಾರ* shaniyazhch* ശനിയാഴ്ച* سنیچر",
    "sunday sundays ravivar* raviwar* itvar* itwar* etvar* robibar* rabibar* रविवार* इतवार* રવિવાર* ਐਤਵਾਰ* রবিবার* দেওবাৰ* ৰবিবাৰ* ରବିବାର* nyayitruk* gnayitruk* nyayirru* ஞாயிற்றுக்கிழமை* ஞாயிறு* aadivar* adivar* ఆదివార* bhanuvar* ಭಾನುವಾರ* ರವಿವಾರ* njayarazhch* ഞായറാഴ്ച* اتوار")
MONTHS = (
    "jan january जनवरी जानेवारी જાન્યુઆરી ਜਨਵਰੀ জানুয়ারি জানুয়ারী জানুৱাৰী ଜାନୁଆରୀ ஜனவரி* జనవరి* ಜನವರಿ* ജനുവരി* جنوری", "feb february फरवरी फेब्रुवारी ફેબ્રુઆરી ਫਰਵਰੀ ফেব্রুয়ারি ফেব্রুয়ারী ফেব্ৰুৱাৰী ଫେବୃଆରୀ பிப்ரவரி* ఫిబ్రవరి* ಫೆಬ್ರವರಿ* ഫെബ്രുവരി* فروری",
    "mar march मार्च માર્ચ ਮਾਰਚ মার্চ মাৰ্চ ମାର୍ଚ୍ଚ மார்ச்* మార్చి* ಮಾರ್ಚ್* മാർച്ച്* مارچ", "apr april अप्रैल एप्रिल એપ્રિલ ਅਪ੍ਰੈਲ এপ্রিল এপ্ৰিল ଅପ୍ରେଲ ஏப்ரல்* ఏప్రిల్* ಏಪ್ರಿಲ್* ഏപ്രിൽ* اپریل",
    "may मई मे મે ਮਈ মে ମଇ மே మే ಮೇ മേയ് മെയ് مئی", "jun june जून જૂન ਜੂਨ জুন ଜୁନ ஜூன்* జూన్* ಜೂನ್* ജൂൺ* جون", "jul july जुलाई जुलै જુલાઈ ਜੁਲਾਈ জুলাই ଜୁଲାଇ ஜூலை* జూలై* ಜುಲೈ* ജൂലൈ* جولائی",
    "aug august अगस्त ऑगस्ट ઓગસ્ટ ਅਗਸਤ আগস্ট আগষ্ট ଅଗଷ୍ଟ ஆகஸ்ட்* ఆగస్ట* ಆಗಸ್ಟ್* ഓഗസ്റ്റ്* اگست", "sep sept september सितंबर सितम्बर सप्टेंबर સપ્ટેમ્બર ਸਤੰਬਰ সেপ্টেম্বর ছেপ্টেম্বৰ ସେପ୍ଟେମ୍ବର செப்டம்பர்* సెప్టెంబర్* ಸೆಪ್ಟೆಂಬರ್* സെപ്റ്റംബർ* ستمبر",
    "oct october अक्टूबर अक्तूबर ऑक्टोबर ઓક્ટોબર ਅਕਤੂਬਰ অক্টোবর অক্টোবৰ ଅକ୍ଟୋବର அக்டோபர்* అక్టోబర్* ಅಕ್ಟೋಬರ್* ഒക്ടോബർ* اکتوبر", "nov november नवंबर नवम्बर नोव्हेंबर નવેમ્બર ਨਵੰਬਰ নভেম্বর নৱেম্বৰ ନଭେମ୍ବର நவம்பர்* నవంబర్* నవంబరు* ನವೆಂಬರ್* നവംബർ* نومبر",
    "dec december दिसंबर दिसम्बर डिसेंबर ડિસેમ્બર ਦਸੰਬਰ ডিসেম্বর ডিচেম্বৰ ଡିସେମ୍ବର டிசம்பர்* డిసెంబర్* డిసెంబరు* ಡಿಸೆಂಬರ್* ഡിസംബർ* دسمبر")
DATE = "tarikh* tareekh* taareekh* tareek तारीख* तारखे* તારીખ* ਤਰੀਕ* ਤਾਰੀਖ* তারিখ* তাৰিখ* ତାରିଖ* thethi* dhethi* தேதி* thedi* tedi* తేదీ* తారీఖు* ತಾರೀಖ* ದಿನಾಂಕ* theeyathi* തീയതി* തിയതി* تاریخ*"
JOIN = ("ko के को का की ke ka ki la ਨੂੰ ਦੇ ਦੀ ને ના ની রে তে anru andru அன்று அன்னைக்கு naadu రోజున నాడు ರಂದು کو کے کی")      # a small word straight after a time word belongs to the time
LEAD = "at on by in the this around for from about till until before coming next every each of to"      # an English small word straight before it
SOON = "this next coming on by every each"      # makes a weekday a day of the plan, not a word of the story
HELLO = ("please pls plz kindly raji hey hi ok okay can could would will you u me i want need to mujhe mujhko muze mujhse mala mainu maine mane amake amaake amay moke enakku ennaku yenakku ennai naaku naku nanage nanige enikku enikk enne zara jara "
         "मुझे मुझको मुझसे मला મને કૃપા ਮੈਨੂੰ আমাকে আমায় মোক ମୋତେ எனக்கு என்னை தயவு செய்து నాకు దయచేసి నన్ను ನನಗೆ ನನ್ನನ್ನು ದಯವಿಟ್ಟು എനിക്ക് എന്നെ ദയവായി مجھے مجھ प्लीज कृपया कृपा ज़रा जरा")
TAIL = ("ki ke ka ko liye lie baat bare mein की के का को लिए लिये बात बारे में साठी बद्दल માટે ની નું ਦੀ ਦੇ ਦਾ ਲਈ ਬਾਰੇ কথা জন্য জন্যে বিষয়ে ପାଇଁ କଥା అని ಅಂತ ಎಂದು എന്ന് என்று னு کی کے کا کو لیے that to about for and")
HEAD = "to that about of for and then ki कि की तो :"

# ---------------------------------------------------------------- "remind me", "remember", "stop everything", "my reminders"
ASKS = {      # first word → the words that may follow it. "yaad dilana" asks; "yaad dilata hai" (it reminds me of …) does not, so endings are listed whole
    "yaad yad yaadh": "dila dilana dilaana dilao dilaao dilaiye dilaye dilaiyega dilwa dilwana dilwao dilva dilvana diladena diladijiye dila-do karana karaana karao kara karwa karwana karwao karva karvana karvao karwado karvado diwa diwana diwao "
                      "karav karavjo karavje karavo karavsho apav apavjo apavje apavo devdavjo",
    "याद": "दिला दिलाना दिलाओ दिलाइए दिलाइये दिलाइएगा दिलाएं दिलवा दिलवाना दिलवाओ दिलवाइए करा कराना कराओ कराइए करवा करवाना करवाओ दिलादो दिलादेना", "आठवण": "कर करा करून करुन करशील करावी द्या दे देशील", "aathvan athvan aathavan athavan aathwan": "kar kara karun karoon de dya",
    "યાદ": "કરાવ કરાવજે કરાવજો કરાવો કરાવશો કરાવી અપાવ અપાવજે અપાવજો અપાવો દેવડાવ દેવડાવજો દેવરાવજો", "ਯਾਦ": "ਕਰਵਾ ਕਰਵਾਓ ਕਰਵਾਉਣਾ ਕਰਵਾਈਂ ਕਰਵਾਇਓ ਕਰਵਾਉਣੀ ਕਰਾ ਕਰਾਓ ਕਰਾਉਣਾ ਕਰਾਈਂ ਦਿਵਾ ਦਿਵਾਓ ਦਿਵਾਉਣਾ ਦਿਵਾਈਂ ਦਿਲਾ ਦਿਲਾਓ ਦਿਲਾਉਣਾ",
    "মনে": "করিয়ে করিয়েদাও করাও করিও করাইয়া", "mone": "koriye korie koriyo korio karie koraiya", "মনত": "পেলাই পেলোৱাই", "monot": "pelai", "ମନେ": "ପକାଇ ପକେଇ ପକାଅ ପକାଇଦିଅ ପକାଇଦେବ", "mane": "pakai pakei pakaa",
    "நினைவு ஞாபக* நினைவ்": "படுத்து படுத்துங்கள் படுத்துங்க படுத்தவும் பண்ணு பண்ணுங்க", "ninaivu nyabagam gnabagam nabagam nyabagap gnabagap nyabagapa": "paduthu paduthunga paduthungal paduthavum pannu pannunga padutthu",
    "గుర్తు": "చేయి చేయండి చెయ్యి చెయ్యండి చెయ్ చేయ్ చేస్తావా చేస్తారా చేయవా చేయగలవా", "gurthu gurtu guruthu": "cheyi cheyyi chey cheyandi cheyyandi chesthava chestava", "ನೆನಪು ಜ್ಞಾಪನೆ ಜ್ಞಾಪಕ": "ಮಾಡು ಮಾಡಿ ಮಾಡಿಸು ಮಾಡಿಸಿ ಮಾಡಿಕೊಡು ಮಾಡಿಕೊಡಿ", "nenapu": "maadu madu maadi madi madisu maadisu madisi",
    "یاد": "دلا دلانا دلاؤ دلائیں دلائیے دلوا دلوانا کرا کروا کرانا کروانا کراؤ",
    "remind": "me myself us pannu pannunga panu pannungal cheyi cheyyi chey cheyandi cheyyandi maadu madu maadi madi cheyyu cheyyane cheyyuka cheyyoo karo karna karde kardo karwa karwana karjo karje kara koro korio korun"}
ASK_ONE = ("yaaddila yaaddilana நினைவூட்டு நினைவூட்டுங்கள் நினைவூட்டுங்க நினைவூட்டவும் நினைவூட்ட நினைவூட்டுவாயா நினைவுபடுத்து நினைவுபடுத்துங்கள் நினைவுபடுத்துங்க நினைவுபடுத்தவும் ஞாபகப்படுத்து ஞாபகப்படுத்துங்கள் ஞாபகப்படுத்துங்க ஞாபகப்படுத்தவும் ஞாபகப்படுத்த "
           "ninaivootu ninaivoottu ninaivootunga ninaivoottunga ninaivupaduthu ninaivupaduthunga nyabagapaduthu nyabagapaduthunga nyabagappaduthu nyabagappaduthunga gnabagapaduthu gnabagapaduthunga nabagapaduthu "
           "గుర్తుచేయి గుర్తుచేయండి గుర్తుచెయ్యి గుర్తుచెయ్యండి గుర్తుచెయ్ ನೆನಪಿಸು ನೆನಪಿಸಿ ನೆನಪಿಸಿರಿ ಜ್ಞಾಪಿಸು ಜ್ಞಾಪಿಸಿ nenapisu nenapisi "
           "ഓർമ്മിപ്പിക്കൂ ഓർമിപ്പിക്കൂ ഓർമ്മിപ്പിക്കുക ഓർമിപ്പിക്കുക ഓർമ്മിപ്പിക്കണം ഓർമിപ്പിക്കണം ഓർമ്മിപ്പിക്കണേ ഓർമിപ്പിക്കണേ ഓർമ്മിപ്പിക്ക് ഓർമിപ്പിക്ക് ഓർമ്മിപ്പിക്കുമോ ഓർമിപ്പിക്കുമോ ഓർമ്മിപ്പിക്കാമോ ഓർമ്മപ്പെടുത്തൂ ഓർമപ്പെടുത്തൂ ഓർമ്മപ്പെടുത്തുക ഓർമ്മപ്പെടുത്തണം ഓർമ്മപ്പെടുത്തണേ "
           "ormippikku ormippikkoo ormippikkuka ormippikkane ormippikkanam ormipikku ormmippikku ormippikkumo ormapeduthu ormappeduthu ormappeduthoo ମନେପକାଅ ସ୍ମରଣକରାଅ")
MILD = "zaroor zarur jarur jaroor zaroorse bhi please जरूर जरुर भी जरा नक्की ਜਰੂਰ જરૂર"      # may stand between the two words
AND_DO = ("do dena de dijiye dijiyega dijie dedo deo dio dya din dao dilao debe deben deba dianti dia diba dis don karo दो देना दे दीजिए दीजिये दीजिएगा देशील द्या देशील દે દો દેજો દેજે દેશો ਦੇ ਦਿਓ ਦਿਉ ਦੇਣਾ ਦੇਈਂ ਦਿਓਗੇ দাও দিও দিয়ো দিন দেবেন দেবে দিবেন দিবে দিস দে দিয়া দিবা দিব দিয়ক ଦିଅ ଦେବ ଦେବେ ଦିଅନ୍ତୁ ଦେ دو دینا دیں دیجیے دیجئے "
          "hai है ہے வேண்டும் venum vendum வேணும் முடியுமா mudiyuma கொள்")
NOUN = "reminder reminders remainder remainders रिमाइंडर* रिमाइन्डर* रीमाइंडर* રિમાઇન્ડર* રીમાઇન્ડર* રિમાઈન્ડર* ਰਿਮਾਈਂਡਰ* ਰਿਮਾਇੰਡਰ* রিমাইন্ডার* ৰিমাইণ্ডাৰ* ରିମାଇଣ୍ଡର* ரிமைண்டர்* ரிமைன்டர்* நினைவூட்டல்* రిమైండర్* రిమైండరు* ರಿಮೈಂಡರ್* ജ്ഞാപന* റിമൈൻഡർ* റിമൈന്റർ* ഓർമ്മപ്പെടുത്തൽ* ریمائنڈر ریمائینڈر دہانی"
PUT = ("set add make create put keep save schedule lagao laga lagana lagado laga-do lagaa rakho rakh rakhna banao bana banana daalo dalo daal karo kar kardo vai vainga vaiyunga vaikkavum podu podunga vechidu pettu pettandi pettu idu idi haaku haki hakku vekku vekkane vekkoo veku "
       "koro korun korio diyo muko mukjo kara lav lava laav thev theva सेट लगा लगाओ लगाना लगाइए लगादो रख रखो रखना बना बनाओ डाल डालो लाव लावा ठेव ठेवा કર કરો મૂક મૂકો લગાવો સેટ ਲਗਾ ਲਗਾਓ ਲਾ ਲਾਓ ਲਾਉਣਾ ਸੈੱਟ ਸੈਟ দাও দিন সেট করো করুন রাখো লাগাও ছেট ৰাখা "
       "வை வைக்கவும் வைங்க வையுங்கள் போடு போடுங்க செட் அமை அமைக்கவும் సెట్ పెట్టు పెట్టండి పెట్టవా ಸೆಟ್ ಇಡು ಇಡಿ ಹಾಕು ಹಾಕಿ ಮಾಡು ಮಾಡಿ സെറ്റ് വെക്കൂ വെക്ക് വയ്ക്കൂ വെക്കണം ചെയ്യൂ ଲଗାଅ ରଖ ସେଟ୍ କର لگا لگاؤ لگانا سیٹ رکھو رکھ")
NOT = ("don't dont don’t not never stop mat nahi nahin mathi nako nakos na-karna venda vendam vaddu beda venda मत नहीं नको नकोस नका ના નહીં નહિ ન ਨਾ ਨਹੀਂ না নালাগে ନାହିଁ ନା வேண்டாம் வேணாம் వద్దు ಬೇಡ വേണ്ട نہیں مت نہ")
CANCEL = ("cancel delete remove clear stop off disable hatao hata hatado band bandh रद्द हटा हटाओ हटाना बंद बन्द काढ काढून કાઢ કાઢો બંધ રદ ਹਟਾ ਹਟਾਓ ਬੰਦ ਰੱਦ বাতিল বন্ধ মুছে মুছো বাতিল ବନ୍ଦ ହଟାଅ ரத்து நீக்கு நீக்கவும் నిలిపివేయి తీసేయి తొలగించు రద్దు ರದ್ದು ತೆಗೆ ಅಳಿಸು റദ്ദാക്കൂ നീക്കൂ ഒഴിവാക്കൂ منسوخ ہٹا بند")
WHAT = ("how why what which where who when whose does did do is are was were kaise kese kyun kyu kahan kaun kaunsa kitne kab eppadi epdi yen enna ela enduku ekkada hege yake elli engane enthu evide kivabe kibhabe kemon keno kothay kevi kem kyare kasa kase kuthe kiven "
        "कैसे क्यों क्यू कहाँ कहां कौन कितने कब क्या कसा कसे कसं कुठे काय કેવી કેમ ક્યારે ક્યાં શું ਕਿਵੇਂ ਕਿਉਂ ਕਿੱਥੇ ਕਦੋਂ ਕੀ কীভাবে কিভাবে কেন কোথায় কখন কী କିପରି କାହିଁକି କେଉଁଠି எப்படி ஏன் எங்கே எப்போது என்ன ఎలా ఎందుకు ఎక్కడ ఎప్పుడు ఏమి ಹೇಗೆ ಯಾಕೆ ಎಲ್ಲಿ ಯಾವಾಗ ಏನು എങ്ങനെ എന്തുകൊണ്ട് എവിടെ എപ്പോൾ എന്ത് کیسے کیوں کہاں کب کیا")
SHOW = ("show list see open view what which dikhao dikha batao bata kya dekhna kaattu kaattunga sollu sollunga choopinchu cheppu thorisu torisu kaanikku kaanikkoo dekhao bolo batavo dakhav dakhva दिखाओ दिखा दिखाइए दिखाएं दिखाएँ बताओ बता क्या दाखव दाखवा सांग બતાવો બતાવ દેખાડો ਦਿਖਾਓ ਦੱਸੋ ਵਿਖਾਓ দেখাও দেখান বলো ଦେଖାଅ କୁହ "
        "காட்டு காட்டுங்கள் காட்டுங்க சொல்லு சொல்லுங்கள் என்ன చూపించు చూపించండి చెప్పు ఏమిటి ತೋರಿಸು ತೋರಿಸಿ ಹೇಳು ಏನು കാണിക്കൂ കാണിക്ക് പറയൂ എന്തൊക്കെ دکھاؤ بتاؤ کیا")
KEEP = {"yaad yad": "rakho rakhna rakh rakhiye rakhiyega rakhe rakhjo rakhje", "याद": "रखो रखना रख रखिए रखिये रखिएगा रखें", "लक्षात": "ठेव ठेवा ठेवशील असूदे", "lakshat": "thev theva", "યાદ": "રાખ રાખજે રાખજો રાખો", "ਯਾਦ": "ਰੱਖ ਰੱਖੋ ਰੱਖਣਾ ਰੱਖੀਂ ਰੱਖਿਓ",
        "মনে": "রেখো রাখো রাখবেন রাখবে রেখ রাখিস রাখুন", "mone": "rekho rakho rakhbe rakhben rakhun", "মনত": "ৰাখা ৰাখিবা ৰাখক", "ମନେ": "ରଖ ରଖିବ ରଖନ୍ତୁ ରଖିଥା", "நினைவில் ஞாபகத்தில் ஞாபகம் நினைவு": "வை வைக்கவும் வைங்க வைத்துக்கொள் வைத்துக்கொள்ளுங்கள் வச்சுக்கோ வச்சிக்கோ வச்சுக்கோங்க கொள்", "nyabagam gnabagam nabagam ninaivil": "vai vainga vechuko vechukko vachuko vachukko",
        "గుర్తు": "పెట్టుకో పెట్టుకోండి ఉంచుకో ఉంచుకోండి", "gurthu gurtu": "pettuko pettukondi unchuko", "ನೆನಪು ನೆನಪಿನಲ್ಲಿ": "ಇಡು ಇಡಿ ಇಟ್ಟುಕೋ ಇಟ್ಟುಕೊಳ್ಳಿ", "ഓർമ്മയിൽ ഓർമയിൽ": "വെക്കൂ വെക്കുക വയ്ക്കൂ സൂക്ഷിക്കൂ", "یاد": "رکھو رکھنا رکھ رکھیں رکھیے"}
KEEP_ONE = "గుర్తుంచుకో గుర్తుంచుకోండి గుర్తుపెట్టుకో గుర్తుపెట్టుకోండి ನೆನಪಿಡು ನೆನಪಿಡಿ ನೆನಪಿಟ್ಟುಕೋ ನೆನಪಿಟ್ಟುಕೊಳ್ಳಿ ನೆನಪಿನಲ್ಲಿಡು ನೆನಪಿನಲ್ಲಿಡಿ ഓർത്തുവെക്കൂ ഓർത്തുവയ്ക്കൂ ഓർത്തുവെക്ക് ഓർത്തുവെക്കണം ഓർത്തോളൂ ഓർത്തിരിക്കൂ ഓർക്കൂ nenapidu nenapittuko orthuvekku orthuvekkoo orthuvakku"
ALL_OF = "sab sabhi sabkuch saare saara sagla sagle sarva badhu badhum shob sob ellam ellame ellathaiyum anni antha anta ella ellavannu ellaam सब सभी सबकुछ सारे सारा सगळं सगळे सर्व બધું બધુ બધા ਸਭ ਸਾਰੇ ਸਾਰਾ সব সবকিছু সকলো ସବୁ எல்லாம் எல்லாமே எல்லாத்தையும் எல்லாவற்றையும் అన్నీ అంతా అన్నింటినీ ಎಲ್ಲಾ ಎಲ್ಲ ಎಲ್ಲವನ್ನೂ ಎಲ್ಲವನ್ನು എല്ലാം എല്ലാ سب سارے"
HALTS = "band bandh rok roko rokdo ruko thambav thamb bondho nirthu niruthu niruthunga niruthungal aapu aapandi apu apandi apeyi nillisu nillisi nirthu nirthoo बंद बन्द रोक रोको रोकदो थांबव थांबवा બંધ રોક રોકો ਬੰਦ ਰੋਕ ਰੋਕੋ বন্ধ থামাও থামান বন্ধ ବନ୍ଦ நிறுத்து நிறுத்துங்கள் நிறுத்துங்க நிறுத்தவும் ఆపు ఆపండి ఆపేయి ఆపేయండి ನಿಲ್ಲಿಸು ನಿಲ್ಲಿಸಿ നിർത്തൂ നിർത്തുക നിർത്ത് بند روک روکو"
HALT_REST = "kuch karo kar do dena de kardo automations automation raji please कुछ करो कर दो देना दे करा कर કરો કરી દો દે ਕਰੋ ਕਰ ਦਿਓ ਕੁਝ ਕੁਛ করো করুন করে দাও কৰা কৰক কর କର କରନ୍ତୁ ਦੇ کچھ کرو کر دو"

ALARM = "alarm alaram alarum अलार्म* अलॉर्म* અલાર્મ* ਅਲਾਰਮ* অ্যালার্ম* আলার্ম* এলার্ম* এলাৰ্ম* ଆଲାର୍ମ* அலாரம்* அலார்ம்* అలారం* అలారమ్* ಅಲಾರಂ* ಅಲಾರಾಂ* ಅಲಾರಮ್* അലാറം* അലാം* الارم"
WAKE = ("utha uthana uthao uthado uthav uthavaa jaga jagana jagao jagado jagad jagadjo jagadje jagiye jagie ezhuppu ezhupu ezhuppunga eluppu lepu lepandi ebbisu ebbisi unarthu unarthoo vilichunarthu "
        "उठा उठाना उठाओ उठादो उठव उठवा जगा जगाना जगाओ जगादो जागं जागवा જગાડ જગાડો જગાડજો જગાડજે ઉઠાડ ઉઠાડો ਜਗਾ ਜਗਾਓ ਜਗਾਉਣਾ ਜਗਾਈਂ ਉਠਾ ਉਠਾਓ জাগিয়ে জাগাও জগাই ଉଠାଅ ଉଠାଇ ଜଗାଅ எழுப்பு எழுப்புங்க எழுப்புங்கள் எழுப்பவும் எழுப்பி లేపు లేపండి నిద్రలేపు ಎಬ್ಬಿಸು ಎಬ್ಬಿಸಿ ഉണർത്തൂ ഉണർത്തുക ഉണർത്ത് വിളിച്ചുണർത്തൂ جگا جگانا جگاؤ اٹھا اٹھانا")      # somebody who wants to be woken means the morning
LEAVE = ("no nope nah leave skip forget nothing nevermind rehne rehnedo rahne rahnedo rehndo chhodo chodo chhod chhoddo jaane jaanedo jane janedo rahu rahudya rehva rehvado thak thaak vidu vittudu vidunga paravala paravailla vadiley vadileyi vadileyandi bidu bidi vittekku vitteru रहने रहनेदो छोड़ो छोड़ छोडो जाने जानेदो राहू राहूदे राहूद्या राहुद्या सोड सोडा રહેવા રહેવાદે રહેવાદો છોડ છોડો "
         "ਰਹਿਣ ਰਹਿਣਦੇ ਛੱਡ ਛੱਡੋ থাক থাকুক ছাড়ো থাকক এৰি ଥାଉ ଛାଡ଼ ଛାଡ଼ନ୍ତୁ விடு விட்டுடு விடுங்க விட்டுடுங்க பரவாயில்லை వదిలేయ్ వదిలేయి వదిలేయండి వదిలెయ్ ಬಿಡು ಬಿಡಿ ಬಿಟ್ಟುಬಿಡು വിട്ടേക്ക് വിട്ടേക്കൂ വിട് رہنے چھوڑو چھوڑ جانے")
LEAVE_REST = "it that this thanks thank now mind bas abhi kuch bhai ji haan बस अभी कुछ जी"

EN = frozenset("one two three four five six seven eight nine ten eleven twelve fifteen twenty thirty a an half min mins minute minutes hour hours hr hrs day days week weeks later in after within o'clock oclock clock am pm noon midnight morning mornings afternoon afternoons evening evenings night nights today "
               "tonight tomorrow tmrw tmr tomorow tommorow daily everyday nightly every each monday mondays tuesday tuesdays wednesday wednesdays thursday thursdays friday fridays saturday saturdays sunday sundays past quarter to jan january feb february mar march apr april may jun june jul july aug august sep sept september oct october nov november dec december st nd rd th "
               "at on by the this around for from about till until before coming next of".split())


# ---------------------------------------------------------------- comparing words
_CHILLU = str.maketrans({"ൺ": "ണ്", "ൻ": "ന്", "ർ": "ര്", "ൽ": "ല്", "ൾ": "ള്", "ൿ": "ക്"})      # Malayalam writes these two ways
_DROP = re.compile("[\u200b-\u200f\u2060\ufeff\u093c\u09bc\u0a3c\u0abc\u0b3c]")      # joiners and the dot under a letter: many people leave them out
def _norm(w: str) -> str:
    return _DROP.sub("", unicodedata.normalize("NFC", w).lower().replace("’", "'")).translate(_CHILLU).replace("ँ", "ं").replace("ઁ", "ં")

class _Words:
    """Whole words and beginnings ("subah*") with what they mean."""
    def __init__(self, *groups: tuple[object, str]):
        self.whole: dict[str, set] = {}; self.begin: dict[str, dict[str, set]] = {}
        for tag, words in groups:
            for w in words.split():
                n = _norm(w.rstrip("*"))
                if w.endswith("*"): self.begin.setdefault(n[:2], {}).setdefault(n, set()).add(tag)
                self.whole.setdefault(n, set()).add(tag)
    def of(self, n: str) -> frozenset:
        best = max((b for b in self.begin.get(n[:2]) or () if n.startswith(b)), key=len, default=None)
        return frozenset((self.whole.get(n) or set()) | (self.begin[n[:2]][best] if best else set()))

_T = _Words(*[(("unit", u), w) for u, w in UNITS.items()], ("half", HALF), *[(("add", v), w) for v, w in ADD.items()], ("after", AFTER), ("in", IN), ("of", OF), ("clock", CLOCK), ("span", SPAN),
            *[(("part", p), w) for p, w in PARTS.items()], *[(("day", d), w) for d, w in DAYS.items()], ("daily", DAILY), ("every", EVERY), *[(("wd", i), w) for i, w in enumerate(WEEKDAYS)], *[(("mon", i), w) for i, w in enumerate(MONTHS, 1)],
            ("date", DATE), ("join", JOIN), ("tonight", "tonight"), ("noon", "noon"), ("midnight", "midnight"), ("third", "மறுநாள்* marunaal*"), ("eedi", "ఈ ee ಈ"))
_N = {_norm(w): v for v, ws in NUMBERS.items() for w in ws.split()}
_ENDS = tuple(sorted({_norm(w) for w in "টা টায় টার টে টেয় টো টোয় টায়ে টাত ଟା ଟାରେ மணிக்கு மணி గంటలకు గంటకు ಗಂಟೆಗೆ മണിക്ക് മണി".split()}, key=len, reverse=True))      # written on to the number: সাতটায়
_VERBS = frozenset(("do", "did", "does", "is", "are", "was", "were", "when"))      # "laga do" is no question
_HALVES = tuple(_norm(w) for w in "అర আধ അര அரை ಅರ್ಧ अर्धा आधा".split())
_ADDS = {_norm(w): v for v, ws in ADD.items() for w in ws.split()}
_set = lambda s: frozenset(_norm(w) for w in s.split())  # noqa: E731
_ONE = _set("a an one ek एक એક ਇੱਕ একটা একটি এটা ଗୋଟେ ଗୋଟିଏ ஒரு ఒక ಒಂದು ഒരു ایک my mera mere मेरा")
_JOIN, _LEAD, _SOON, _HELLO, _TAIL, _HEAD = map(_set, (JOIN, LEAD, SOON, HELLO, TAIL, HEAD)); _TWO_MEANINGS = _set("sham மாலை காலை saver nights")      # a trick, a garland, a leg
_MILD, _AND_DO, _NOT, _WHAT, _SHOW, _PUT, _CANCEL = map(_set, (MILD, AND_DO, NOT, WHAT, SHOW, PUT, CANCEL))
_ALARM, _WAKE, _LEAVE, _LEAVE_REST = _Words(("alarm", ALARM)), _set(WAKE), _set(LEAVE), _set(LEAVE_REST)
_NOUN = _Words(("noun", NOUN)); _pairs = lambda d: [(_Words(("x", a)), _set(b)) for a, b in d.items()]  # noqa: E731
_ASKS, _KEEPS, _ASK_ONE, _KEEP_ONE, _ALL, _HALTS, _HALT_REST = _pairs(ASKS), _pairs(KEEP), _set(ASK_ONE), _set(KEEP_ONE), _set(ALL_OF), _set(HALTS), _set(HALT_REST)

_CUT = re.compile(r"\d{1,4}[/-]\d{1,2}[/-]\d{2,4}|\d{1,2}/\d{1,2}(?![\d/])|\d+(?:[:.]\d+)?|[apAP]\.\s?[mM]\b\.?|[^\s\d,;!?()\[\]\"“”‘।॥۔؟،:/…–—\-.+₹&*#@]+(?:['’][^\s\d,;!?()\[\]\"“”‘।॥۔؟،:/…–—\-.+₹&*#@]+)*")

class Word(NamedTuple):
    n: str; at: int; end: int; tags: frozenset
    def is_(self, kind: str): return next((t[1] for t in self.tags if isinstance(t, tuple) and t[0] == kind), None)

def _words(text: str) -> list[Word]:
    out = []
    for m in _CUT.finditer(text[:600]):
        w, a, b = m[0], m.start(), m.end(); n = _norm(w)
        if not n: continue
        if n[0].isdigit(): out.append(Word(n, a, b, frozenset())); continue
        if re.fullmatch(r"[ap]\.? ?m\.?", n): out.append(Word(n[0] + "m", a, b, frozenset({"ampm"}))); continue
        if not n.isascii(): n = n.replace("'", "")
        if (h := next((x for x in _HALVES if n.startswith(x) and len(n) > len(x)), None)) and (t := _T.of(n[len(h):])) and ("clock" in t or any(x == ("unit", "hour") for x in t)): out += [Word(h, a, b, _T.of(h)), Word(n[len(h):], a, b, t)]; continue      # అరగంటలో, আধঘণ্টা
        plus = next((p for p in _ADDS if len(p) > 2 and n.startswith(p) and len(n) > len(p)), None)      # साडेनऊ, সাড়েনটা
        rest = n[len(plus):] if plus else n; end = next((e for e in _ENDS if rest.endswith(e) and rest[:-len(e)] in _N), None)
        if end or (plus and rest in _N):
            if plus: out.append(Word(plus, a, b, _T.of(plus)))
            out.append(Word(rest[:-len(end)] if end else rest, a, b, frozenset()))
            if end: out.append(Word(end, a, b, _T.of(end)))
        else: out.append(Word(n, a, b, _T.of(n)))
    return out


# ---------------------------------------------------------------- the time
class Moment(NamedTuple):
    due: int; trigger: str; said: str; rest: str; hour: int; minute: int; day: int | None; own: bool      # day: 0 today, 1 tomorrow …; own: said in an Indian language
    day_name: int | None = None

class HourlyRepeat(Exception):
    """ "Every 2 hours": RAJI repeats by the day or the week only, and must say so instead of setting one reminder."""
    def __init__(self, rest: str = ""): self.rest = rest

def _number(T: list[Word], i: int) -> tuple[float | None, int, bool, bool]:
    """(value, index after it, written as a word, sure to be a clock: 18:30). Handles साढ़े, half past, 2.5 and dedh."""
    if i >= len(T): return None, i, False, False
    w = T[i]; add = w.is_("add")
    if w.n in ("half", "quarter") and i + 2 < len(T) and T[i + 1].n in ("past", "to"):
        v, j, word, _ = _number(T, i + 2); d = 0.5 if w.n == "half" else 0.25
        return (v + d if T[i + 1].n == "past" else v - d, j, True, True) if v and v == int(v) else (None, i, False, False)
    if add is not None:
        v, j, _, _ = _number(T, i + 1)
        return (v + add, j, True, False) if v and v == int(v) else (1 + add, i + 1, True, False)
    if w.n[0].isdigit():
        if "/" in w.n or "-" in w.n: return None, i, False, False
        if ":" in w.n:
            h, m = w.n.split(":")[:2]; return (int(h) + int(m) / 60, i + 1, False, True) if len(m) == 2 and int(h) < 24 and int(m) < 60 else (None, i, False, False)
        if "." in w.n:
            h, m = w.n.split("."); return (int(h) + (int(m) / 60 if len(m) == 2 and int(m) < 60 else float("0." + m)), i + 1, False, False) if len(h) < 4 and len(m) < 3 else (None, i, False, False)
        return (int(w.n), i + 1, False, False) if len(w.n) < 4 else (None, i, False, False)
    if w.n in _N: return _N[w.n], i + 1, True, False
    if "half" in w.tags: return 0.5, i + 1 + (i + 1 < len(T) and T[i + 1].n in ("an", "a")), True, False
    return None, i, False, False

def _wait(text: str, T: list[Word]) -> tuple[float, str, int, int] | None:
    """"in 2 hours", "2 ghante baad", "அரை மணி நேரத்தில்": (how many, of what, first word, word after the last)."""
    for i in range(len(T)):
        v, j, _, sure = _number(T, i)
        if v is None or sure or j >= len(T): continue
        unit = T[j].is_("unit"); k = j + 1
        if "clock" in T[j].tags and k < len(T) and "span" in T[k].tags: unit, k = "hour", k + 1      # 2 மணி நேரம்
        elif T[j].n in ("half", "aur") or not unit: continue
        last = T[k - 1].n; before = i > 0 and ("in" in T[i - 1].tags); own = any(last.endswith(_norm(e)) for e in IN_IT) and last not in EN
        if "clock" in T[j].tags and "span" not in T[k - 1].tags and not own and not (k < len(T) and "after" in T[k].tags): continue      # ಗಂಟೆ is an hour and also o'clock
        g = k + (k < len(T) and "of" in T[k].tags and k + 1 < len(T) and "after" in T[k + 1].tags)
        after = g < len(T) and "after" in T[g].tags; from_now = T[k:k + 2] and [w.n for w in T[k:k + 2]] == ["from", "now"]
        if i > 0 and "every" in T[i - 1].tags and unit in ("min", "hour"): raise HourlyRepeat(_without(text, T, set(range(i - 1, g + 1 if after else k))))
        if before or after or own or from_now: return v, unit, i - before, g + 1 if after else k + 2 if from_now else k
    return None

def _clock(T: list[Word], skip: range) -> tuple[float, str, int, int, bool] | None:
    """(hours, "am" | "pm" | "", first word, word after the last, 24-hour writing). Words that say it surely come first: "9 baje", "6 pm", "18:30", then "at 6", then "subah 9"."""
    weak = None
    for i in range(len(T)):
        if i in skip: continue
        w = T[i]
        if "noon" in w.tags and i and T[i - 1].n in ("at", "by", "12", "tomorrow", "today", "before", "every"): return 12.0, "x", i - (T[i - 1].n == "12"), i + 1, True
        if "midnight" in w.tags: return 24.0, "x", i, i + 1, True
        v, j, word, sure = _number(T, i)
        if v is None or not 0 <= v < 25: continue
        if j < len(T) and T[j].n in ("se", "to", "ते", "से", "તે", "থেকে") and not sure:      # "9 se 10 baje": from nine
            v2, j2, _, _ = _number(T, j + 1)
            if v2 is not None and j2 < len(T) and ("ampm" in T[j2].tags or "clock" in T[j2].tags): j = j2
        nxt = T[j] if j < len(T) else None; long = nxt is not None and "clock" in nxt.tags and j + 1 < len(T) and "span" in T[j + 1].tags
        two = not word and re.fullmatch(r"(?:0\d|1\d|2\d)[:.]\d\d", T[i].n) is not None
        if nxt is not None and "ampm" in nxt.tags and 0 < v < 13: return v, nxt.n, i, j + 1, False
        if nxt is not None and "clock" in nxt.tags and not long and v <= 24:
            k = j + 1; ap = T[k].n if k < len(T) and "ampm" in T[k].tags else ""
            return v, ap, i, k + bool(ap), v > 12 or two
        if nxt is not None and (nxt.is_("unit") or "date" in nxt.tags or nxt.is_("mon") or nxt.n in ("st", "nd", "rd", "th")): continue
        if sure: return v, "", i, j, two or v >= 13 or v < 1
        if word or weak: continue
        before = T[i - 1] if i else None; close = [p for p in (before and before.is_("part"), nxt and nxt.is_("part")) if p]
        if before is not None and before.n == "at" or before is not None and before.n in ("by", "around", "before", "till", "until", "after") and (nxt is None or nxt.tags) and v == int(v): weak = (v, "", i, j, v > 12 or two) if v < 24 else None
        elif close and v == int(v) and int(v) in FITS[close[0]]: weak = (v, "", i, j, False)
        elif before is not None and "tonight" in before.tags and v == int(v) and int(v) in FITS["night"]: weak = (v, "", i, j, False)
    return weak

def _date(T: list[Word], now: dt.datetime) -> tuple[dt.date, int, int, bool] | None:
    """(the day, first word, word after the last, the year was said). Day first, as India writes it."""
    def day(y, m, d):
        try: return dt.date(y, m, d)
        except ValueError: return None
    for i, w in enumerate(T):
        if w.n[0].isdigit() and ("/" in w.n or w.n.count("-") == 2):
            p = [int(x) for x in re.split(r"[/-]", w.n)]; y = p[2] + (2000 if p[2] < 100 else 0) if len(p) == 3 else now.year
            if len(p) == 3 and p[0] > 31: p, y = [p[2], p[1], p[0]], p[0]
            if d := day(y, p[1], p[0]): return d, i, i + 1, len(p) == 3
        if not re.fullmatch(r"\d{1,2}", w.n): continue
        n = int(w.n); j = i + 1 + (i + 1 < len(T) and T[i + 1].n in ("st", "nd", "rd", "th")); k = j + (j < len(T) and T[j].n == "of")
        if k < len(T) and (m := T[k].is_("mon")):
            y = int(T[k + 1].n) if k + 1 < len(T) and re.fullmatch(r"20\d\d", T[k + 1].n) else None
            if d := day(y or now.year, m, n): return d, i, k + 1 + bool(y), bool(y)
        if i and (m := T[i - 1].is_("mon")) and T[i - 1].n not in ("may", "mar", "मे", "মে", "மே", "మే") and (d := day(now.year, m, n)): return d, i - 1, j, False
        ordinal = j > i + 1 and i > 0 and T[i - 1].n in ("the", "on", "by"); named = j < len(T) and "date" in T[j].tags
        if (ordinal or named) and 1 <= n <= 31:
            y, m = now.year, now.month
            for _ in range(3):
                if (d := day(y, m, n)) and d >= now.date(): return d, i, j + named, False
                y, m = (y + 1, 1) if m == 12 else (y, m + 1)
    return None

def moment(text: str, now: int, soft: bool = False) -> Moment | None:
    """The time in these words, India time, always in the future. soft: the words are an answer to "when?" or a wish, so "friday" or "shaam ko" alone is enough.
    Without am, pm or a part of the day the next such hour counts ("at 6" said at ten in the morning is six in the evening); for another day 1 to 5 is the afternoon."""
    T = _words(text); t = dt.datetime.fromtimestamp(now / 1000, IST); used: set[int] = set()
    if not T: return None
    ahead = None
    if w := _wait(text, T):
        v, unit, a, b = w; used.update(range(a, b))
        if unit in ("min", "hour"): return _made(text, T, used, now + int(v * (MIN if unit == "min" else HOUR)), "at", t, None)
        ahead = int(v * (7 if unit == "week" else 1)) or 1
    date = _date(T, t); skip = range(date[1], date[2]) if date else range(0)
    c = _clock(T, skip)
    if date: used.update(skip)
    if c: used.update(range(c[2], c[3]))
    day = part = wd = None; trigger = "at"; near = (lambda i: min(abs(i - x) for x in used)) if used else (lambda i: 0)
    for i, w in enumerate(T):
        if i in used and not (c and i in range(c[2], c[3])): continue
        nxt = T[i + 1] if i + 1 < len(T) else None; prev = T[i - 1] if i else None
        if "tonight" in w.tags: day, part = 0, "night"; used.add(i); continue
        if "eedi" in w.tags and nxt is not None and nxt.is_("unit") == "day": day = 0; used.update((i, i + 1)); continue
        d = w.is_("day")
        if d is not None and day is None and not (w.n == "kal" and prev is not None and prev.n == "aaj"):
            if d == 1 and nxt is not None and "third" in nxt.tags: d = 2; used.add(i + 1)
            if w.n == "tomorrow" and i > 1 and T[i - 1].n == "after" and T[i - 2].n == "day": d = 2; used.update((i - 2, i - 1))
            day = d; used.add(i); continue
        if "daily" in w.tags: trigger = "daily"; used.add(i); continue
        if "every" in w.tags and nxt is not None:
            if nxt.is_("wd") is not None: trigger, wd = "weekly", nxt.is_("wd"); used.update((i, i + 1)); continue
            if nxt.is_("unit") == "day" or nxt.is_("part") or "daily" in nxt.tags:
                trigger = "daily"; used.update((i, i + 1) if not nxt.is_("part") else (i,)); part = nxt.is_("part") or part
                if nxt.is_("part"): used.add(i + 1)
                continue
            if nxt.is_("unit") == "week": trigger = "weekly"; used.update((i, i + 1)); continue
        if (x := w.is_("wd")) is not None and wd is None and (c or soft or prev is not None and (prev.n in _SOON) or w.n not in EN):
            wd = x; used.add(i); trigger = "weekly" if w.n in EN and w.n.endswith("days") else trigger; continue
    spots = [(near(i), i, w.is_("part")) for i, w in enumerate(T) if w.is_("part") and not (c and c[2] <= i < c[3])]
    if spots and part is None:
        gap, i, p = min(spots); lone = not c and day is None and ahead is None and wd is None and trigger == "at" and not date
        if not lone and (gap <= 3 or not c) or soft and lone and _is_time(T, i): part = p; used.add(i)
    if c is None and day is None and ahead is None and wd is None and part is None and trigger == "at" and date is None: return None
    if c is None and day == 0 and part is None and date is None and wd is None: return None      # "today" alone is no time yet
    if ahead is not None and c is None and part is None: return _made(text, T, used, now + ahead * DAY, "at", t, None)      # "in 2 days": this time of the day
    base = t if date is None else t.replace(year=date[0].year, month=date[0].month, day=date[0].day)
    plus = 0; told = day is not None or ahead is not None or wd is not None or date is not None
    if c:
        v, ap, _, _, full = c; mins = round(v * 60); h, mi = mins // 60, mins % 60
        if ap in ("am", "pm"): h = h % 12 + (12 if ap == "pm" else 0)
        elif not full and 1 <= h <= 12:
            if part: h, plus = _of_part(h, part)
            elif told or trigger != "at": h = 12 if h == 12 else h + 12 if h < 6 else h
            else:
                two = [x for x in ((h % 12), (h % 12) + 12) if t.replace(hour=x, minute=mi, second=0, microsecond=0) > t]; h = two[0] if two else h % 12
        if h >= 24: h, plus = h - 24, plus + 1
    else: h, mi = (PART_HOUR[part] if part else 9), 0
    if date is not None and trigger != "weekly": wd = None      # "Sunday 03-01-2027": the date says it
    step = (wd - base.weekday()) % 7 if wd is not None else (day or 0) if ahead is None else ahead
    due = (base + dt.timedelta(days=step + plus)).replace(hour=h, minute=mi, second=0, microsecond=0)
    if due <= t:
        if date and not date[3]:
            try: due = due.replace(year=due.year + 1)
            except ValueError: return None
        elif date: return None
        else: due += dt.timedelta(days=7 if wd is not None else 1)
    return _made(text, T, used, int(due.timestamp() * 1000), trigger, t, wd)

def _is_time(T: list[Word], i: int) -> bool:
    """A part of the day that stands alone: "raat ko", "in the evening", "மாலையில்"; not "rat poison" and not "buy a garland" (மாலை)."""
    w = T[i]; nxt = T[i + 1].n if i + 1 < len(T) else ""; prev = T[i - 1].n if i else ""
    if len(T) == 1: return True
    if w.n in EN: return prev in ("this", "the", "in", "at", "every", "by") or i == 0 and len(T) < 3
    return nxt in _JOIN or w.n not in _TWO_MEANINGS

def _of_part(h: int, part: str) -> tuple[int, int]:
    """(hour of 24, days to add): twelve and one to four at night belong to the next morning."""
    if part == "morning": return (0 if h == 12 else h), 0
    if part == "night": return (0, 1) if h == 12 else (h, 1) if h < 5 else (h + 12, 0)
    if part == "afternoon": return (h if h >= 10 else h + 12), 0
    return (h + 12 if h < 12 else 0), 0

def _made(text: str, T: list[Word], used: set[int], due: int, trigger: str, t: dt.datetime, wd: int | None) -> Moment:
    for i in sorted(used):      # the small words that belong to the time
        if i + 1 < len(T) and T[i + 1].n in _JOIN and i + 1 not in used and T[i].n not in EN: used.add(i + 1)
        j = i - 1
        while j >= 0 and j not in used and T[j].n in _LEAD and T[j].n in EN and (T[i].n in EN or T[i].n[0].isdigit()): used.add(j); j -= 1
    d = dt.datetime.fromtimestamp(due / 1000, IST); kept = sorted(used)
    once = [i for i in kept if trigger == "at" or not ("daily" in T[i].tags or "every" in T[i].tags or trigger == "daily" and T[i].is_("unit") == "day" and i and "every" in T[i - 1].tags)]      # the repeat is in `trigger`
    return Moment(due, trigger, " ".join(dict.fromkeys(text[T[i].at:T[i].end] for i in once)), _without(text, T, used), d.hour, d.minute, (d.date() - t.date()).days, any(T[i].n not in EN and not T[i].n[0].isdigit() for i in kept), d.weekday() if trigger == "weekly" else None)

def _without(text: str, T: list[Word], used: set[int]) -> str:
    out, at = [], 0
    for i in sorted(used, key=lambda i: T[i].at):
        if T[i].at >= at: out.append(text[at:T[i].at]); at = T[i].end
        else: at = max(at, T[i].end)
    out.append(text[at:]); return " ".join(" ".join(out).split()).strip(" ,.;:-–—।॥۔?!")

def time_of(text: str, when: str | None, now: int) -> Moment | None:
    """The time of a reminder whose time may be given apart ("3 pm", "5", "friday"). What the words themselves say belongs to it: "every day" and "9 am", "at 3 pm" and "tomorrow"; `when` comes first where both say the same thing."""
    at = (when or "").strip(); own = moment(text, now)
    if not at: return own
    if not (m := moment(at, now, soft=True)): at = "at " + at; m = moment(at, now, soft=True)
    return (moment(f"{at} {text}", now) or m) if m and own else m or own

def alarm(text: str, now: int) -> tuple[int, int, bool] | bool | None:
    """An alarm that is asked for, with its hour: (hour, minute, tomorrow was said). "Wake me at 6" is six in the morning, also in the afternoon; "alarm at 6" is the next six o'clock.
    None: no alarm, or no hour found. False: every few hours, which no alarm can do."""
    T = _words(text); low = [w.n for w in T]; wake = any(w in _WAKE for w in low) or any(a == "wake" and b in ("me", "us", "up") for a, b in zip(low, low[1:]))
    if not wake and not any(_ALARM.of(w) for w in low): return None
    try: m = moment(text, now)
    except HourlyRepeat: return False
    c = _clock(T, range(0)) if m else None
    if not c: return None
    bare = not c[4] and c[1] == "" and not any(w.is_("part") or "tonight" in w.tags for w in T)
    return (m.hour - 12 if wake and bare and 16 <= m.hour < 24 else m.hour), m.minute, any(w.is_("day") == 1 for w in T)


# ---------------------------------------------------------------- "remind me"
class Wish(NamedTuple): text: str; when: Moment | None; hourly: bool = False

def _pair(T: list[Word], pairs, ones: frozenset) -> tuple[int, int] | None:
    """The words that ask, from the end of the sentence: (first, word after the last). None when a "not" stands with them."""
    for i in range(len(T) - 1, -1, -1):
        end = None
        if T[i].n in ones: end = i + 1
        else:
            j = i + 1
            while j < len(T) and j < i + 3 and T[j].n in _MILD: j += 1
            if j < len(T) and any(T[j].n in second and first.of(T[i].n) for first, second in pairs): end = j + 1
        if end is None: continue
        while end < len(T) and T[end].n in _AND_DO and end < i + 6: end += 1
        if (i and T[i - 1].n in _NOT) or (i > 1 and T[i - 2].n in _NOT and T[i - 1].n in ("ever", "you", "please")) or (end < len(T) and T[end].n in _NOT): return None
        return i, end
    return None

def wish(text: str, now: int) -> Wish | None:
    T = _words(text); span = None
    if not T: return None
    low = [w.n for w in T]
    for i in range(len(T) - 3):      # "don't let me forget to …"
        if low[i] in ("don't", "dont", "not") and low[i + 1:i + 4] == ["let", "me", "forget"]: span = (i - (i > 0 and low[i - 1] == "do"), i + 4); break
    span = span or _pair(T, _ASKS, _ASK_ONE); noun = next((i for i, w in enumerate(T) if _NOUN.of(w.n)), None)
    asked = bool(span)
    if not span and noun is not None:
        if low[0] in _WHAT or any(w in _CANCEL or w in _WHAT and w not in _VERBS for w in low): return None
        put = next((k for k in [*range(noun + 1, min(noun + 5, len(T))), *range(noun - 1, max(noun - 5, -1), -1)] if low[k] in _PUT), None)
        if put is not None:
            a, b = min(noun, put), max(noun, put)
            if b - a > 1 and any(w not in ("a", "an", "the", "my", "one", "new", "ek", "एक", "please", "me", "for") for w in low[a + 1:b]): used = {noun, put}
            else: used = set(range(a, b + 1))
            while b + 1 < len(T) and low[b + 1] in _AND_DO: b += 1; used.add(b)
            if a and low[a - 1] in _ONE: used.add(a - 1)
            return _wished(text, T, used, now, True)
        if noun == 0 and len(T) > 1: return _wished(text, T, {0}, now, False)
        return None
    if not asked: return None
    if low[span[0]] == "remind":      # "why did you remind me", "how do I ask you to remind me"
        if any(w in _WHAT for w in low[:span[0]] if w not in ("do", "is", "are", "when")): return None
    used = set(range(*span))
    while noun is not None and noun not in used and _NOUN.of(low[noun]) and low[noun] in ("دہانی",): used.add(noun)
    return _wished(text, T, used, now, True)

def _wished(text: str, T: list[Word], used: set[int], now: int, sure: bool) -> Wish | None:
    left = " ".join(_without(text, T, used).split()); hourly = False
    try: m = moment(left, now, soft=True)
    except HourlyRepeat as e: m, hourly, left = None, True, e.rest
    what = trim(m.rest if m else left)
    if not m and not hourly:
        if not sure: return None      # "reminder about the fee" with no time: a talk about it, not an order
        first = _norm(what.split(" ")[0]) if what else ""
        if first in ("what", "how", "why", "who", "where", "which", "whose") : return None      # "remind me what GST is" is a question
    return Wish(what[:300], m, hourly)

def trim(s: str) -> str:
    """Takes off what only held the sentence together: "mujhe …", "… ki", "to …"."""
    w = s.split()
    clean = lambda x: _norm(x.strip(" ,.;:-–—।॥۔?!\"“”"))  # noqa: E731
    while w and (clean(w[0]) in _HEAD or clean(w[0]) in _HELLO or not clean(w[0])): w.pop(0)
    while w and (clean(w[-1]) in _TAIL or clean(w[-1]) in ("please", "pls", "plz", "raji", "mujhe", "मुझे", "मुझको", "मला", "મને", "ਮੈਨੂੰ", "আমাকে", "মোক", "ମୋତେ", "எனக்கு", "నాకు", "ನನಗೆ", "എനിക്ക്", "എന്നെ", "مجھے", "enakku", "naaku", "nanage", "enikku", "mala", "mane", "mainu", "amake") or not clean(w[-1])): w.pop()
    return " ".join(w).strip(" ,.;:-–—।॥۔")

def keep(text: str) -> str | None:
    """What to remember, when the asking word stands at the end or the beginning: "meri dukaan Sunday ko band rehti hai, yaad rakhna"."""
    T = _words(text); span = _pair(T, _KEEPS, _KEEP_ONE)
    if not span or not (span[1] == len(T) or span[0] == 0): return None
    if any(w.n in _WHAT for w in T[:2]): return None
    return trim(_without(text, T, set(range(*span)))) or None

def halt(text: str) -> bool:
    """ "Sab band karo": all of it, and nothing else in the sentence."""
    T = [w.n for w in _words(text)]
    return 2 <= len(T) <= 7 and any(w in _ALL for w in T) and any(w in _HALTS for w in T) and all(w in _ALL or w in _HALTS or w in _HALT_REST or w in _HELLO or w in _AND_DO for w in T)

def no(text: str) -> bool:
    """The short answer to RAJI's own question: "no", "leave it", "rehne do", "வேண்டாம்"."""
    T = [w.n for w in _words(text)]
    return 0 < len(T) < 5 and any(w in _LEAVE or w in _NOT or w in _CANCEL for w in T) and all(w in _LEAVE or w in _NOT or w in _CANCEL or w in _LEAVE_REST or w in _HELLO or w in _AND_DO for w in T)

def cancels(text: str) -> bool: return no(text) and any(w.n in _CANCEL for w in _words(text))

def question(text: str) -> bool:
    T = [w.n for w in _words(text)]
    return text.rstrip().endswith(("?", "؟")) or bool(T) and (T[0] in _WHAT or T[-1] in _WHAT and T[-1] not in _VERBS)

def asks_list(text: str) -> bool:
    T = [w.n for w in _words(text)]
    return len(T) < 9 and any(_NOUN.of(w) for w in T) and any(w in _SHOW for w in T) and not any(w in _CANCEL for w in T)


# ---------------------------------------------------------------- saying it back
#        today, tomorrow, every day, every {d}, Monday to Sunday
DAY_WORDS = {
    "en": ("today", "tomorrow", "every day", "every {d}", "Monday Tuesday Wednesday Thursday Friday Saturday Sunday"), "hi": ("आज", "कल", "हर दिन", "हर {d}", "सोमवार मंगलवार बुधवार गुरुवार शुक्रवार शनिवार रविवार"),
    "hi-Latn": ("aaj", "kal", "har din", "har {d}", "Somvar Mangalvar Budhvar Guruvar Shukravar Shanivar Ravivar"), "mr": ("आज", "उद्या", "दररोज", "दर {d}ी", "सोमवार मंगळवार बुधवार गुरुवार शुक्रवार शनिवार रविवार"),
    "gu": ("આજે", "આવતીકાલે", "દરરોજ", "દર {d}ે", "સોમવાર મંગળવાર બુધવાર ગુરુવાર શુક્રવાર શનિવાર રવિવાર"), "pa": ("ਅੱਜ", "ਕੱਲ੍ਹ", "ਹਰ ਰੋਜ਼", "ਹਰ {d}", "ਸੋਮਵਾਰ ਮੰਗਲਵਾਰ ਬੁੱਧਵਾਰ ਵੀਰਵਾਰ ਸ਼ੁੱਕਰਵਾਰ ਸ਼ਨੀਵਾਰ ਐਤਵਾਰ"),
    "bn": ("আজ", "আগামীকাল", "প্রতিদিন", "প্রতি {d}", "সোমবার মঙ্গলবার বুধবার বৃহস্পতিবার শুক্রবার শনিবার রবিবার"), "as": ("আজি", "কাইলৈ", "প্ৰতিদিনে", "প্ৰতি {d}", "সোমবাৰ মঙ্গলবাৰ বুধবাৰ বৃহস্পতিবাৰ শুকুৰবাৰ শনিবাৰ দেওবাৰ"),
    "or": ("ଆଜି", "ଆସନ୍ତାକାଲି", "ପ୍ରତିଦିନ", "ପ୍ରତି {d}", "ସୋମବାର ମଙ୍ଗଳବାର ବୁଧବାର ଗୁରୁବାର ଶୁକ୍ରବାର ଶନିବାର ରବିବାର"), "ta": ("இன்று", "நாளை", "தினமும்", "ஒவ்வொரு {d}யும்", "திங்கட்கிழமை செவ்வாய்க்கிழமை புதன்கிழமை வியாழக்கிழமை வெள்ளிக்கிழமை சனிக்கிழமை ஞாயிற்றுக்கிழமை"),
    "te": ("ఈరోజు", "రేపు", "ప్రతిరోజూ", "ప్రతి {d}", "సోమవారం మంగళవారం బుధవారం గురువారం శుక్రవారం శనివారం ఆదివారం"), "kn": ("ಇಂದು", "ನಾಳೆ", "ಪ್ರತಿದಿನ", "ಪ್ರತಿ {d}", "ಸೋಮವಾರ ಮಂಗಳವಾರ ಬುಧವಾರ ಗುರುವಾರ ಶುಕ್ರವಾರ ಶನಿವಾರ ಭಾನುವಾರ"),
    "ml": ("ഇന്ന്", "നാളെ", "എല്ലാ ദിവസവും", "എല്ലാ {d}യും", "തിങ്കളാഴ്ച ചൊവ്വാഴ്ച ബുധനാഴ്ച വ്യാഴാഴ്ച വെള്ളിയാഴ്ച ശനിയാഴ്ച ഞായറാഴ്ച"), "ur": ("آج", "کل", "ہر روز", "ہر {d}", "سوموار منگل بدھ جمعرات جمعہ ہفتہ اتوار")}
SAY = {      # set: it will remind · ask: written down, but a time is missing · what: nothing to remind of was said · hourly: cannot repeat by the hour · mine: the button · care: somebody who may hurt themselves (English: rji_zero.CARE_SAY)
    "en": {"set": "Reminder set for {when}: {text}.", "ask": "I wrote it down: {text}. When should I remind you? For example “tomorrow at 9 am”.", "what": "What should I remind you of?", "hourly": "I can repeat a reminder every day or every week, not every few hours. Tell me one time, like “every day at 9 am”.",
           "kept": "Remembered: “{text}”. You can see and delete it under Memory & data.", "stop": "Done. All your RAJI automations are paused and the acting switches are off. Chat stays on.",
           "list": "Your open reminders: {items}", "none": "You have no open reminders.", "off": "Reminders are switched off right now, so I didn't set one.", "fine": "Okay, I left it.", "mine": "My reminders"},
    "hi": {"set": "रिमाइंडर सेट है: {text} ({when})।", "ask": "लिख लिया: {text}। कब याद दिलाना है? जैसे “कल सुबह 9 बजे”।", "what": "किस बात की याद दिलानी है?", "hourly": "रिमाइंडर हर दिन या हर हफ़्ते दोहराया जा सकता है, हर कुछ घंटे में नहीं। एक समय बताइए, जैसे “रोज़ सुबह 9 बजे”।",
           "kept": "याद रखा: “{text}”। इसे मेमोरी और डेटा में देख और हटा सकते हैं।", "stop": "ठीक है। RAJI के अपने-आप होने वाले सभी काम रोक दिए गए हैं। चैट चालू है।",
           "list": "आपके बाकी रिमाइंडर: {items}", "none": "कोई रिमाइंडर बाकी नहीं है।", "off": "रिमाइंडर अभी बंद हैं, इसलिए कोई सेट नहीं हुआ।", "fine": "ठीक है, रहने दिया।", "mine": "मेरे रिमाइंडर",
           "care": "मुझे दुख है कि अभी सब इतना मुश्किल लग रहा है। आपको यह अकेले नहीं झेलना है। 14416 (टेली-मानस) पर कॉल करें: यह मुफ़्त है, दिन-रात खुला है और कई भारतीय भाषाओं में बात होती है। अगर अभी ख़तरा है तो 112 पर कॉल करें। हो सके तो किसी एक भरोसेमंद इंसान को बताएँ और उनके पास रहें। मैं एक ऑटोमेटेड सहायक हूँ, इसलिए किसी इंसान से मदद ज़रूर लें।"},
    "hi-Latn": {"set": "Reminder set hai: {text} ({when}).", "ask": "Likh liya: {text}. Kab yaad dilana hai? Jaise “kal subah 9 baje”.", "what": "Kis baat ki yaad dilani hai?", "hourly": "Reminder har din ya har hafte dohraya ja sakta hai, har kuch ghante mein nahi. Ek samay bataiye, jaise “roz subah 9 baje”.",
                "kept": "Yaad rakha: “{text}”. Ise Memory & data mein dekh aur hata sakte hain.", "stop": "Theek hai. RAJI ke apne-aap hone wale saare kaam rok diye gaye hain. Chat chalu hai.",
           "list": "Aapke baaki reminder: {items}", "none": "Koi reminder baaki nahi hai.", "off": "Reminder abhi band hain, isliye koi set nahi hua.", "fine": "Theek hai, rehne diya.", "mine": "Mere reminder",
           "care": "Mujhe dukh hai ki abhi sab itna mushkil lag raha hai. Aapko yeh akele nahi jhelna hai. 14416 (Tele-MANAS) par call karein: yeh muft hai, din-raat khula hai aur kai Bhartiya bhashaon mein baat hoti hai. Agar abhi khatra hai to 112 par call karein. Ho sake to kisi ek bharosemand insaan ko batayein aur unke paas rahein. Main ek automated sahayak hoon, isliye kisi insaan se madad zaroor lein."},
    "mr": {"set": "रिमाइंडर लावला आहे: {text} ({when}).", "ask": "लिहून ठेवले: {text}. कधी आठवण करून द्यायची? जसे “उद्या सकाळी 9 वाजता”.", "what": "कशाची आठवण करून द्यायची?", "hourly": "रिमाइंडर दररोज किंवा दर आठवड्याला पुन्हा येऊ शकतो, दर काही तासांनी नाही. एक वेळ सांगा, जसे “दररोज सकाळी 9 वाजता”.",
           "kept": "लक्षात ठेवले: “{text}”. मेमरी आणि डेटा मध्ये ते पाहता आणि काढता येते.", "stop": "ठीक आहे. RAJI ची आपोआप होणारी सर्व कामे थांबवली आहेत. चॅट सुरू आहे.",
           "list": "तुमचे बाकी रिमाइंडर: {items}", "none": "एकही रिमाइंडर बाकी नाही.", "off": "रिमाइंडर सध्या बंद आहेत, म्हणून लावला नाही.", "fine": "ठीक आहे, राहू दिले.", "mine": "माझे रिमाइंडर",
           "care": "आत्ता सगळं खूप कठीण वाटतंय याचं मला वाईट वाटतं. तुम्हाला हे एकट्याने सहन करायचं नाही. 14416 (टेली-मानस) वर कॉल करा: तो मोफत आहे, दिवस-रात्र सुरू असतो आणि अनेक भारतीय भाषांत बोलता येतं. आत्ता धोका असेल तर 112 वर कॉल करा. शक्य असेल तर विश्वासातील एका व्यक्तीला सांगा आणि त्यांच्याजवळ राहा. मी एक स्वयंचलित सहायक आहे, म्हणून कृपया एखाद्या माणसाची मदत घ्या."},
    "gu": {"set": "રિમાઇન્ડર સેટ છે: {text} ({when}).", "ask": "લખી લીધું: {text}. ક્યારે યાદ કરાવું? જેમ કે “કાલે સવારે 9 વાગ્યે”.", "what": "શું યાદ કરાવું?", "hourly": "રિમાઇન્ડર દરરોજ અથવા દર અઠવાડિયે ફરી આવી શકે, દર થોડા કલાકે નહીં. એક સમય કહો, જેમ કે “દરરોજ સવારે 9 વાગ્યે”.",
           "kept": "યાદ રાખ્યું: “{text}”. મેમરી અને ડેટામાં તે જોઈ અને કાઢી શકો છો.", "stop": "બરાબર. RAJI ના આપમેળે થતા બધાં કામ રોકી દીધાં છે. ચેટ ચાલુ છે.",
           "list": "તમારા બાકી રિમાઇન્ડર: {items}", "none": "કોઈ રિમાઇન્ડર બાકી નથી.", "off": "રિમાઇન્ડર હમણાં બંધ છે, એટલે સેટ થયું નથી.", "fine": "ઠીક છે, રહેવા દીધું.", "mine": "મારા રિમાઇન્ડર",
           "care": "અત્યારે બધું આટલું મુશ્કેલ લાગે છે એનું મને દુઃખ છે. તમારે આ એકલા સહન કરવાનું નથી. 14416 (ટેલી-માનસ) પર કૉલ કરો: તે મફત છે, દિવસ-રાત ચાલુ છે અને ઘણી ભારતીય ભાષાઓમાં વાત થાય છે. અત્યારે જોખમ હોય તો 112 પર કૉલ કરો. બની શકે તો વિશ્વાસુ વ્યક્તિને કહો અને તેમની પાસે રહો. હું એક ઓટોમેટેડ સહાયક છું, તેથી કૃપા કરીને કોઈ માણસની મદદ લો."},
    "pa": {"set": "ਰਿਮਾਈਂਡਰ ਸੈੱਟ ਹੈ: {text} ({when})।", "ask": "ਲਿਖ ਲਿਆ: {text}। ਕਦੋਂ ਯਾਦ ਕਰਵਾਉਣਾ ਹੈ? ਜਿਵੇਂ “ਕੱਲ੍ਹ ਸਵੇਰੇ 9 ਵਜੇ”।", "what": "ਕਿਸ ਗੱਲ ਦੀ ਯਾਦ ਕਰਵਾਉਣੀ ਹੈ?", "hourly": "ਰਿਮਾਈਂਡਰ ਹਰ ਰੋਜ਼ ਜਾਂ ਹਰ ਹਫ਼ਤੇ ਦੁਹਰਾਇਆ ਜਾ ਸਕਦਾ ਹੈ, ਹਰ ਕੁਝ ਘੰਟਿਆਂ ਬਾਅਦ ਨਹੀਂ। ਇੱਕ ਸਮਾਂ ਦੱਸੋ, ਜਿਵੇਂ “ਰੋਜ਼ ਸਵੇਰੇ 9 ਵਜੇ”।",
           "kept": "ਯਾਦ ਰੱਖਿਆ: “{text}”। ਮੈਮੋਰੀ ਅਤੇ ਡਾਟਾ ਵਿੱਚ ਇਸਨੂੰ ਵੇਖ ਅਤੇ ਹਟਾ ਸਕਦੇ ਹੋ।", "stop": "ਠੀਕ ਹੈ। RAJI ਦੇ ਆਪਣੇ-ਆਪ ਹੋਣ ਵਾਲੇ ਸਾਰੇ ਕੰਮ ਰੋਕ ਦਿੱਤੇ ਗਏ ਹਨ। ਚੈਟ ਚਾਲੂ ਹੈ।",
           "list": "ਤੁਹਾਡੇ ਬਾਕੀ ਰਿਮਾਈਂਡਰ: {items}", "none": "ਕੋਈ ਰਿਮਾਈਂਡਰ ਬਾਕੀ ਨਹੀਂ ਹੈ।", "off": "ਰਿਮਾਈਂਡਰ ਇਸ ਵੇਲੇ ਬੰਦ ਹਨ, ਇਸ ਲਈ ਸੈੱਟ ਨਹੀਂ ਹੋਇਆ।", "fine": "ਠੀਕ ਹੈ, ਰਹਿਣ ਦਿੱਤਾ।", "mine": "ਮੇਰੇ ਰਿਮਾਈਂਡਰ",
           "care": "ਮੈਨੂੰ ਅਫ਼ਸੋਸ ਹੈ ਕਿ ਇਸ ਵੇਲੇ ਸਭ ਕੁਝ ਇੰਨਾ ਔਖਾ ਲੱਗ ਰਿਹਾ ਹੈ। ਤੁਹਾਨੂੰ ਇਹ ਇਕੱਲੇ ਨਹੀਂ ਸਹਿਣਾ। 14416 (ਟੈਲੀ-ਮਾਨਸ) 'ਤੇ ਕਾਲ ਕਰੋ: ਇਹ ਮੁਫ਼ਤ ਹੈ, ਦਿਨ-ਰਾਤ ਖੁੱਲ੍ਹਾ ਹੈ ਅਤੇ ਕਈ ਭਾਰਤੀ ਭਾਸ਼ਾਵਾਂ ਵਿੱਚ ਗੱਲ ਹੁੰਦੀ ਹੈ। ਜੇ ਹੁਣੇ ਖ਼ਤਰਾ ਹੈ ਤਾਂ 112 'ਤੇ ਕਾਲ ਕਰੋ। ਹੋ ਸਕੇ ਤਾਂ ਕਿਸੇ ਭਰੋਸੇਯੋਗ ਇਨਸਾਨ ਨੂੰ ਦੱਸੋ ਅਤੇ ਉਨ੍ਹਾਂ ਦੇ ਕੋਲ ਰਹੋ। ਮੈਂ ਇੱਕ ਆਟੋਮੇਟਿਡ ਸਹਾਇਕ ਹਾਂ, ਇਸ ਲਈ ਕਿਸੇ ਇਨਸਾਨ ਦੀ ਮਦਦ ਜ਼ਰੂਰ ਲਓ।"},
    "bn": {"set": "রিমাইন্ডার সেট হয়েছে: {text} ({when})।", "ask": "লিখে রাখলাম: {text}। কখন মনে করিয়ে দেব? যেমন “কাল সকাল ৯টায়”।", "what": "কী মনে করিয়ে দেব?", "hourly": "রিমাইন্ডার প্রতিদিন বা প্রতি সপ্তাহে আসতে পারে, কয়েক ঘণ্টা পর পর নয়। একটা সময় বলুন, যেমন “প্রতিদিন সকাল ৯টায়”।",
           "kept": "মনে রাখলাম: “{text}”। মেমরি ও ডেটা-তে এটি দেখতে ও মুছতে পারেন।", "stop": "ঠিক আছে। RAJI-র নিজে থেকে চলা সব কাজ থামানো হয়েছে। চ্যাট চালু আছে।",
           "list": "আপনার বাকি রিমাইন্ডার: {items}", "none": "কোনো রিমাইন্ডার বাকি নেই।", "off": "রিমাইন্ডার এখন বন্ধ আছে, তাই সেট হয়নি।", "fine": "ঠিক আছে, থাক।", "mine": "আমার রিমাইন্ডার",
           "care": "এখন সবকিছু এত কঠিন লাগছে জেনে খারাপ লাগছে। এটা আপনাকে একা সহ্য করতে হবে না। 14416 (টেলি-মানস) নম্বরে ফোন করুন: এটা বিনামূল্যে, দিনরাত খোলা, আর অনেক ভারতীয় ভাষায় কথা বলা যায়। এখনই বিপদ থাকলে 112-তে ফোন করুন। পারলে বিশ্বাসের একজনকে বলুন আর তাঁর কাছে থাকুন। আমি একটি স্বয়ংক্রিয় সহায়ক, তাই দয়া করে একজন মানুষের সাহায্য নিন।"},
    "as": {"set": "ৰিমাইণ্ডাৰ ছেট হ'ল: {text} ({when})।", "ask": "লিখি থ'লোঁ: {text}। কেতিয়া মনত পেলাই দিম? যেনে “কাইলৈ ৰাতিপুৱা ৯ বজাত”।", "what": "কি মনত পেলাই দিম?", "hourly": "ৰিমাইণ্ডাৰ প্ৰতিদিনে বা প্ৰতি সপ্তাহত আহিব পাৰে, কেইঘণ্টামান পিছে পিছে নহয়। এটা সময় কওক, যেনে “প্ৰতিদিনে ৰাতিপুৱা ৯ বজাত”।",
           "kept": "মনত ৰাখিলোঁ: “{text}”। মেম'ৰি আৰু ডাটাত ইয়াক চাব আৰু মচিব পাৰি।", "stop": "ঠিক আছে। RAJI-ৰ নিজে নিজে চলা সকলো কাম বন্ধ কৰা হ'ল। চেট চলি আছে।",
           "list": "আপোনাৰ বাকী ৰিমাইণ্ডাৰ: {items}", "none": "কোনো ৰিমাইণ্ডাৰ বাকী নাই।", "off": "ৰিমাইণ্ডাৰ এতিয়া বন্ধ আছে, সেয়ে ছেট নহ'ল।", "fine": "ঠিক আছে, থাকক।", "mine": "মোৰ ৰিমাইণ্ডাৰ",
           "care": "এতিয়া সকলো ইমান কঠিন লাগিছে শুনি দুখ পালোঁ। আপুনি এইটো অকলে সহিব নালাগে। 14416 (টেলি-মানস) লৈ ফোন কৰক: ই বিনামূলীয়া, দিনে-ৰাতিয়ে খোলা আৰু বহু ভাৰতীয় ভাষাত কথা পাতিব পাৰি। এতিয়াই বিপদ থাকিলে 112 লৈ ফোন কৰক। পাৰিলে বিশ্বাসৰ এজনক কওক আৰু তেওঁৰ ওচৰত থাকক। মই এটা স্বয়ংক্ৰিয় সহায়ক, সেয়ে অনুগ্ৰহ কৰি এজন মানুহৰ সহায় লওক।"},
    "or": {"set": "ରିମାଇଣ୍ଡର ସେଟ୍ ହେଲା: {text} ({when})।", "ask": "ଲେଖି ରଖିଲି: {text}। କେବେ ମନେ ପକାଇବି? ଯେପରି “କାଲି ସକାଳ ୯ଟାରେ”।", "what": "କଣ ମନେ ପକାଇବି?", "hourly": "ରିମାଇଣ୍ଡର ପ୍ରତିଦିନ ବା ପ୍ରତି ସପ୍ତାହରେ ଆସିପାରେ, କିଛି ଘଣ୍ଟା ଅନ୍ତରରେ ନୁହେଁ। ଗୋଟିଏ ସମୟ କୁହନ୍ତୁ, ଯେପରି “ପ୍ରତିଦିନ ସକାଳ ୯ଟାରେ”।",
           "kept": "ମନେ ରଖିଲି: “{text}”। ମେମୋରୀ ଓ ଡାଟାରେ ଏହାକୁ ଦେଖିପାରିବେ ଓ ହଟାଇପାରିବେ।", "stop": "ଠିକ ଅଛି। RAJI ର ନିଜେ ନିଜେ ହେଉଥିବା ସବୁ କାମ ବନ୍ଦ କରାଗଲା। ଚାଟ୍ ଚାଲୁ ଅଛି।",
           "list": "ଆପଣଙ୍କ ବାକି ରିମାଇଣ୍ଡର: {items}", "none": "କୌଣସି ରିମାଇଣ୍ଡର ବାକି ନାହିଁ।", "off": "ରିମାଇଣ୍ଡର ଏବେ ବନ୍ଦ ଅଛି, ତେଣୁ ସେଟ୍ ହେଲା ନାହିଁ।", "fine": "ଠିକ ଅଛି, ଥାଉ।", "mine": "ମୋ ରିମାଇଣ୍ଡର",
           "care": "ଏବେ ସବୁକିଛି ଏତେ କଷ୍ଟ ଲାଗୁଛି ଜାଣି ଦୁଃଖ ଲାଗୁଛି। ଆପଣଙ୍କୁ ଏହା ଏକା ସହିବାକୁ ପଡ଼ିବ ନାହିଁ। 14416 (ଟେଲି-ମାନସ) କୁ ଫୋନ୍ କରନ୍ତୁ: ଏହା ମାଗଣା, ଦିନ-ରାତି ଖୋଲା ଏବଂ ଅନେକ ଭାରତୀୟ ଭାଷାରେ କଥା ହୋଇପାରିବେ। ଏବେ ବିପଦ ଥିଲେ 112 କୁ ଫୋନ୍ କରନ୍ତୁ। ସମ୍ଭବ ହେଲେ ଜଣେ ବିଶ୍ୱାସୀ ଲୋକଙ୍କୁ କୁହନ୍ତୁ ଏବଂ ତାଙ୍କ ପାଖରେ ରୁହନ୍ତୁ। ମୁଁ ଏକ ସ୍ୱୟଂଚାଳିତ ସହାୟକ, ତେଣୁ ଦୟାକରି ଜଣେ ମଣିଷଙ୍କ ସାହାଯ୍ୟ ନିଅନ୍ତୁ।"},
    "ta": {"set": "நினைவூட்டல் அமைக்கப்பட்டது: {text} ({when}).", "ask": "குறித்துக்கொண்டேன்: {text}. எப்போது நினைவூட்ட வேண்டும்? எடுத்துக்காட்டு: “நாளை காலை 9 மணிக்கு”.", "what": "எதை நினைவூட்ட வேண்டும்?", "hourly": "நினைவூட்டலைத் தினமும் அல்லது வாரந்தோறும் திரும்ப அனுப்பலாம், சில மணி நேரத்துக்கு ஒருமுறை அல்ல. ஒரு நேரம் சொல்லுங்கள்: “தினமும் காலை 9 மணிக்கு”.",
           "kept": "நினைவில் வைத்துக்கொண்டேன்: “{text}”. நினைவகம் மற்றும் தரவில் இதைப் பார்க்கலாம், நீக்கலாம்.", "stop": "சரி. RAJI தானாகச் செய்யும் எல்லா வேலைகளும் நிறுத்தப்பட்டன. அரட்டை தொடர்கிறது.",
           "list": "உங்கள் நினைவூட்டல்கள்: {items}", "none": "நினைவூட்டல் எதுவும் இல்லை.", "off": "நினைவூட்டல்கள் இப்போது அணைக்கப்பட்டுள்ளன, அதனால் அமைக்கவில்லை.", "fine": "சரி, விட்டுவிட்டேன்.", "mine": "என் நினைவூட்டல்கள்",
           "care": "இப்போது எல்லாம் இவ்வளவு கடினமாக இருப்பது எனக்கு வருத்தமாக இருக்கிறது. இதை நீங்கள் தனியாகச் சுமக்க வேண்டாம். 14416 (டெலி-மானஸ்) எண்ணை அழையுங்கள்: இது இலவசம், இரவும் பகலும் இயங்கும், பல இந்திய மொழிகளில் பேசலாம். இப்போது ஆபத்து என்றால் 112 எண்ணை அழையுங்கள். முடிந்தால் நீங்கள் நம்பும் ஒருவரிடம் சொல்லி, அவர் அருகில் இருங்கள். நான் ஒரு தானியங்கி உதவியாளர், எனவே தயவுசெய்து ஒரு மனிதரின் உதவியைப் பெறுங்கள்."},
    "te": {"set": "రిమైండర్ సెట్ అయింది: {text} ({when}).", "ask": "రాసుకున్నాను: {text}. ఎప్పుడు గుర్తు చేయాలి? ఉదాహరణకు “రేపు ఉదయం 9 గంటలకు”.", "what": "ఏమి గుర్తు చేయాలి?", "hourly": "రిమైండర్‌ను ప్రతిరోజూ లేదా ప్రతి వారం మళ్లీ పంపవచ్చు, కొన్ని గంటలకు ఒకసారి కాదు. ఒక సమయం చెప్పండి: “ప్రతిరోజూ ఉదయం 9 గంటలకు”.",
           "kept": "గుర్తుంచుకున్నాను: “{text}”. మెమరీ మరియు డేటాలో దీన్ని చూడవచ్చు, తొలగించవచ్చు.", "stop": "సరే. RAJI తనంతట తాను చేసే పనులన్నీ ఆపబడ్డాయి. చాట్ ఆన్‌లో ఉంది.",
           "list": "మీ రిమైండర్లు: {items}", "none": "రిమైండర్లు ఏవీ లేవు.", "off": "రిమైండర్లు ఇప్పుడు ఆఫ్‌లో ఉన్నాయి, అందుకే సెట్ కాలేదు.", "fine": "సరే, వదిలేశాను.", "mine": "నా రిమైండర్లు",
           "care": "ఇప్పుడు అంతా ఇంత కష్టంగా ఉన్నందుకు నాకు బాధగా ఉంది. దీన్ని మీరు ఒంటరిగా మోయాల్సిన అవసరం లేదు. 14416 (టెలి-మానస్) కు కాల్ చేయండి: ఇది ఉచితం, రాత్రింబవళ్లు పనిచేస్తుంది, అనేక భారతీయ భాషల్లో మాట్లాడవచ్చు. ఇప్పుడే ప్రమాదం ఉంటే 112 కు కాల్ చేయండి. వీలైతే మీరు నమ్మే ఒకరికి చెప్పండి, వారి దగ్గర ఉండండి. నేను ఒక ఆటోమేటెడ్ సహాయకుడిని, కాబట్టి దయచేసి ఒక మనిషి సహాయం తీసుకోండి."},
    "kn": {"set": "ರಿಮೈಂಡರ್ ಸೆಟ್ ಆಗಿದೆ: {text} ({when}).", "ask": "ಬರೆದುಕೊಂಡಿದ್ದೇನೆ: {text}. ಯಾವಾಗ ನೆನಪಿಸಬೇಕು? ಉದಾಹರಣೆಗೆ “ನಾಳೆ ಬೆಳಿಗ್ಗೆ 9 ಗಂಟೆಗೆ”.", "what": "ಏನನ್ನು ನೆನಪಿಸಬೇಕು?", "hourly": "ರಿಮೈಂಡರ್ ಪ್ರತಿದಿನ ಅಥವಾ ಪ್ರತಿ ವಾರ ಮತ್ತೆ ಬರಬಹುದು, ಕೆಲವು ಗಂಟೆಗಳಿಗೊಮ್ಮೆ ಅಲ್ಲ. ಒಂದು ಸಮಯ ಹೇಳಿ: “ಪ್ರತಿದಿನ ಬೆಳಿಗ್ಗೆ 9 ಗಂಟೆಗೆ”.",
           "kept": "ನೆನಪಿಟ್ಟುಕೊಂಡಿದ್ದೇನೆ: “{text}”. ಮೆಮೊರಿ ಮತ್ತು ಡೇಟಾದಲ್ಲಿ ಇದನ್ನು ನೋಡಬಹುದು, ಅಳಿಸಬಹುದು.", "stop": "ಸರಿ. RAJI ತಾನಾಗಿ ಮಾಡುವ ಎಲ್ಲಾ ಕೆಲಸಗಳನ್ನು ನಿಲ್ಲಿಸಲಾಗಿದೆ. ಚಾಟ್ ಆನ್ ಇದೆ.",
           "list": "ನಿಮ್ಮ ರಿಮೈಂಡರ್‌ಗಳು: {items}", "none": "ಯಾವುದೇ ರಿಮೈಂಡರ್ ಇಲ್ಲ.", "off": "ರಿಮೈಂಡರ್‌ಗಳು ಈಗ ಆಫ್ ಆಗಿವೆ, ಆದ್ದರಿಂದ ಸೆಟ್ ಆಗಲಿಲ್ಲ.", "fine": "ಸರಿ, ಬಿಟ್ಟಿದ್ದೇನೆ.", "mine": "ನನ್ನ ರಿಮೈಂಡರ್‌ಗಳು",
           "care": "ಈಗ ಎಲ್ಲವೂ ಇಷ್ಟು ಕಷ್ಟವಾಗಿರುವುದಕ್ಕೆ ನನಗೆ ಬೇಸರವಾಗಿದೆ. ಇದನ್ನು ನೀವು ಒಬ್ಬರೇ ಹೊರಬೇಕಾಗಿಲ್ಲ. 14416 (ಟೆಲಿ-ಮಾನಸ್) ಗೆ ಕರೆ ಮಾಡಿ: ಇದು ಉಚಿತ, ಹಗಲು ರಾತ್ರಿ ತೆರೆದಿರುತ್ತದೆ, ಹಲವು ಭಾರತೀಯ ಭಾಷೆಗಳಲ್ಲಿ ಮಾತನಾಡಬಹುದು. ಈಗಲೇ ಅಪಾಯವಿದ್ದರೆ 112 ಗೆ ಕರೆ ಮಾಡಿ. ಸಾಧ್ಯವಾದರೆ ನೀವು ನಂಬುವ ಒಬ್ಬರಿಗೆ ತಿಳಿಸಿ, ಅವರ ಹತ್ತಿರ ಇರಿ. ನಾನು ಒಂದು ಸ್ವಯಂಚಾಲಿತ ಸಹಾಯಕ, ಆದ್ದರಿಂದ ದಯವಿಟ್ಟು ಒಬ್ಬ ಮನುಷ್ಯರ ಸಹಾಯ ಪಡೆಯಿರಿ."},
    "ml": {"set": "ഓർമ്മപ്പെടുത്തൽ സെറ്റ് ചെയ്തു: {text} ({when}).", "ask": "കുറിച്ചുവെച്ചു: {text}. എപ്പോൾ ഓർമ്മിപ്പിക്കണം? ഉദാഹരണത്തിന് “നാളെ രാവിലെ 9 മണിക്ക്”.", "what": "എന്താണ് ഓർമ്മിപ്പിക്കേണ്ടത്?", "hourly": "ഓർമ്മപ്പെടുത്തൽ എല്ലാ ദിവസവും അല്ലെങ്കിൽ എല്ലാ ആഴ്ചയും ആവർത്തിക്കാം, കുറച്ച് മണിക്കൂർ കൂടുമ്പോൾ പറ്റില്ല. ഒരു സമയം പറയൂ: “എല്ലാ ദിവസവും രാവിലെ 9 മണിക്ക്”.",
           "kept": "ഓർത്തുവെച്ചു: “{text}”. മെമ്മറി, ഡാറ്റ എന്നിവയിൽ ഇത് കാണാം, നീക്കം ചെയ്യാം.", "stop": "ശരി. RAJI സ്വയം ചെയ്യുന്ന എല്ലാ ജോലികളും നിർത്തി. ചാറ്റ് ഓണാണ്.",
           "list": "നിങ്ങളുടെ ഓർമ്മപ്പെടുത്തലുകൾ: {items}", "none": "ഓർമ്മപ്പെടുത്തലുകൾ ഒന്നുമില്ല.", "off": "ഓർമ്മപ്പെടുത്തലുകൾ ഇപ്പോൾ ഓഫാണ്, അതിനാൽ സെറ്റ് ചെയ്തില്ല.", "fine": "ശരി, വിട്ടു.", "mine": "എന്റെ ഓർമ്മപ്പെടുത്തലുകൾ",
           "care": "ഇപ്പോൾ എല്ലാം ഇത്ര ബുദ്ധിമുട്ടായി തോന്നുന്നതിൽ എനിക്ക് വിഷമമുണ്ട്. ഇത് നിങ്ങൾ ഒറ്റയ്ക്ക് സഹിക്കേണ്ടതില്ല. 14416 (ടെലി-മാനസ്) എന്ന നമ്പറിൽ വിളിക്കൂ: ഇത് സൗജന്യമാണ്, രാവും പകലും പ്രവർത്തിക്കുന്നു, പല ഇന്ത്യൻ ഭാഷകളിലും സംസാരിക്കാം. ഇപ്പോൾ അപകടമുണ്ടെങ്കിൽ 112-ൽ വിളിക്കൂ. കഴിയുമെങ്കിൽ നിങ്ങൾ വിശ്വസിക്കുന്ന ഒരാളോട് പറയൂ, അവരുടെ അടുത്ത് ഇരിക്കൂ. ഞാൻ ഒരു ഓട്ടോമേറ്റഡ് സഹായിയാണ്, അതിനാൽ ദയവായി ഒരു മനുഷ്യന്റെ സഹായം തേടൂ."},
    "ur": {"set": "یاد دہانی سیٹ ہے: {text} ({when})۔", "ask": "لکھ لیا: {text}۔ کب یاد دلانا ہے؟ جیسے “کل صبح 9 بجے”۔", "what": "کس بات کی یاد دلانی ہے؟", "hourly": "یاد دہانی ہر روز یا ہر ہفتے دہرائی جا سکتی ہے، ہر چند گھنٹے بعد نہیں۔ ایک وقت بتائیں، جیسے “روز صبح 9 بجے”۔",
           "kept": "یاد رکھا: “{text}”۔ اسے میموری اور ڈیٹا میں دیکھ اور ہٹا سکتے ہیں۔", "stop": "ٹھیک ہے۔ RAJI کے خود بخود ہونے والے تمام کام روک دیے گئے ہیں۔ چیٹ چالو ہے۔",
           "list": "آپ کی باقی یاد دہانیاں: {items}", "none": "کوئی یاد دہانی باقی نہیں ہے۔", "off": "یاد دہانیاں ابھی بند ہیں، اس لیے سیٹ نہیں ہوئی۔", "fine": "ٹھیک ہے، رہنے دیا۔", "mine": "میری یاد دہانیاں",
           "care": "مجھے دکھ ہے کہ ابھی سب کچھ اتنا مشکل لگ رہا ہے۔ آپ کو یہ اکیلے نہیں سہنا ہے۔ 14416 (ٹیلی مانس) پر کال کریں: یہ مفت ہے، دن رات کھلا ہے اور کئی ہندوستانی زبانوں میں بات ہوتی ہے۔ اگر ابھی خطرہ ہے تو 112 پر کال کریں۔ ہو سکے تو کسی ایک بھروسے مند انسان کو بتائیں اور ان کے پاس رہیں۔ میں ایک خودکار معاون ہوں، اس لیے کسی انسان سے مدد ضرور لیں۔"}}

# cannot, paused: no full answer · helps, nohelp: the help pages · secret, memoff: not remembered · check, checkkeep: asked before saving · hid: a password was typed · full: no room · safe: somebody is troubled by another person · person, call: buttons
MORE_KEYS = ("cannot", "paused", "helps", "nohelp", "secret", "memoff", "check", "checkkeep", "hid", "full", "safe", "person", "call")
MORE = {
    "en": ("I can't answer that right now. I can still set reminders, remember things and find help pages.", "My full answers are paused for a minute. Please ask again shortly. I can still set reminders, remember things and find help pages.",
           "These help pages answer that:", "I could not find an approved help answer for that. Ask me in other words, or open Help & support.", "I did not keep that. RAJI never remembers passwords, PINs, OTPs or card numbers.", "I did not keep that. Memory is off for this chat.",
           "Please check it. Shall I save this reminder?", "Shall I remember that?", "Please don't share passwords, OTPs or card numbers; LoopVib never asks for them. I hid what you typed.",
           "You have {n} open reminders, the most your plan keeps. Delete one under My reminders, then ask me again.",
           "This can be stopped. Open their profile or the message and choose Block or Report. If somebody threatens you or shares private pictures, call 1930 (cyber crime helpline). If you are in danger now, call 112.", "Get help from a person", "Call {n}"),
    "hi": ("इसका जवाब अभी मेरे पास नहीं है। रिमाइंडर लगाना, बातें याद रखना और मदद के पेज ढूँढना अब भी हो सकता है।", "पूरे जवाब एक मिनट के लिए रुके हैं। थोड़ी देर में फिर पूछिए। रिमाइंडर लगाना, बातें याद रखना और मदद के पेज ढूँढना अब भी हो सकता है।",
           "मदद के इन पेजों में जवाब है:", "इसके लिए मदद का कोई पेज नहीं मिला। दूसरे शब्दों में पूछिए, या सहायता खोलिए।", "यह याद नहीं रखा गया। RAJI में पासवर्ड, पिन, OTP या कार्ड नंबर कभी याद नहीं रखे जाते।", "यह याद नहीं रखा गया। इस चैट के लिए मेमोरी बंद है।",
           "कृपया देख लीजिए। यह रिमाइंडर सेव किया जाए?", "क्या यह याद रखा जाए?", "पासवर्ड, OTP या कार्ड नंबर किसी को न बताइए; LoopVib की तरफ़ से ये कभी नहीं माँगे जाते। जो आपने लिखा था, वह छिपा दिया गया है।",
           "आपके {n} रिमाइंडर बाकी हैं, आपके प्लान में इतने ही रखे जा सकते हैं। मेरे रिमाइंडर में से एक हटाकर फिर कहिए।",
           "इसे रोका जा सकता है। उनकी प्रोफ़ाइल या संदेश खोलकर ब्लॉक या रिपोर्ट चुनिए। कोई धमकी दे या निजी तस्वीरें फैलाए, तो 1930 (साइबर क्राइम हेल्पलाइन) पर कॉल कीजिए। अभी ख़तरा है तो 112 पर कॉल कीजिए।", "किसी इंसान से मदद लें", "{n} पर कॉल करें"),
    "hi-Latn": ("Iska jawab abhi mere paas nahi hai. Reminder lagana, baatein yaad rakhna aur madad ke page dhoondhna ab bhi ho sakta hai.", "Poore jawab ek minute ke liye ruke hain. Thodi der mein phir poochhiye. Reminder lagana, baatein yaad rakhna aur madad ke page dhoondhna ab bhi ho sakta hai.",
           "Madad ke in pages mein jawab hai:", "Iske liye madad ka koi page nahi mila. Doosre shabdon mein poochhiye, ya Help & support kholiye.", "Yeh yaad nahi rakha gaya. RAJI mein password, PIN, OTP ya card number kabhi yaad nahi rakhe jaate.", "Yeh yaad nahi rakha gaya. Is chat ke liye memory band hai.",
           "Kripya dekh lijiye. Yeh reminder save kiya jaye?", "Kya yeh yaad rakha jaye?", "Password, OTP ya card number kisi ko na bataiye; LoopVib ki taraf se ye kabhi nahi maange jaate. Jo aapne likha tha, woh chhipa diya gaya hai.",
           "Aapke {n} reminder baaki hain, aapke plan mein itne hi rakhe ja sakte hain. Mere reminder mein se ek hatakar phir kahiye.",
           "Ise roka ja sakta hai. Unki profile ya message kholkar Block ya Report chuniye. Koi dhamki de ya niji tasveerein phailaye, to 1930 (cyber crime helpline) par call kijiye. Abhi khatra hai to 112 par call kijiye.", "Kisi insaan se madad lein", "{n} par call karein"),
    "mr": ("याचे उत्तर आत्ता माझ्याकडे नाही. रिमाइंडर लावणे, गोष्टी लक्षात ठेवणे आणि मदतीची पाने शोधणे अजूनही होऊ शकते.", "पूर्ण उत्तरे एका मिनिटासाठी थांबली आहेत. थोड्या वेळाने पुन्हा विचारा. रिमाइंडर लावणे, गोष्टी लक्षात ठेवणे आणि मदतीची पाने शोधणे अजूनही होऊ शकते.",
           "मदतीच्या या पानांवर उत्तर आहे:", "यासाठी मदतीचे पान सापडले नाही. वेगळ्या शब्दांत विचारा, किंवा मदत उघडा.", "हे लक्षात ठेवले नाही. RAJI मध्ये पासवर्ड, पिन, OTP किंवा कार्ड नंबर कधीही लक्षात ठेवले जात नाहीत.", "हे लक्षात ठेवले नाही. या चॅटसाठी मेमरी बंद आहे.",
           "कृपया पाहून घ्या. हा रिमाइंडर सेव्ह करायचा का?", "हे लक्षात ठेवायचे का?", "पासवर्ड, OTP किंवा कार्ड नंबर कोणालाही सांगू नका; LoopVib कडून ते कधीही मागितले जात नाहीत. तुम्ही लिहिलेले लपवले आहे.",
           "तुमचे {n} रिमाइंडर बाकी आहेत, तुमच्या प्लॅनमध्ये एवढेच ठेवता येतात. माझे रिमाइंडर मधून एक काढा आणि पुन्हा सांगा.",
           "हे थांबवता येते. त्यांची प्रोफाइल किंवा मेसेज उघडा आणि ब्लॉक किंवा रिपोर्ट निवडा. कोणी धमकी देत असेल किंवा खाजगी फोटो पसरवत असेल, तर 1930 (सायबर क्राइम हेल्पलाइन) वर कॉल करा. आत्ता धोका असेल तर 112 वर कॉल करा.", "एखाद्या माणसाची मदत घ्या", "{n} वर कॉल करा"),
    "gu": ("આનો જવાબ હમણાં મારી પાસે નથી. રિમાઇન્ડર લગાવવું, વાતો યાદ રાખવી અને મદદનાં પેજ શોધવાં હજી પણ થઈ શકે છે.", "પૂરા જવાબ એક મિનિટ માટે અટક્યા છે. થોડી વારમાં ફરી પૂછો. રિમાઇન્ડર લગાવવું, વાતો યાદ રાખવી અને મદદનાં પેજ શોધવાં હજી પણ થઈ શકે છે.",
           "મદદનાં આ પેજમાં જવાબ છે:", "આ માટે મદદનું કોઈ પેજ મળ્યું નહીં. બીજા શબ્દોમાં પૂછો, અથવા મદદ ખોલો.", "આ યાદ રાખ્યું નથી. RAJI માં પાસવર્ડ, પિન, OTP કે કાર્ડ નંબર ક્યારેય યાદ રખાતા નથી.", "આ યાદ રાખ્યું નથી. આ ચેટ માટે મેમરી બંધ છે.",
           "કૃપા કરીને જોઈ લો. આ રિમાઇન્ડર સેવ કરવું?", "આ યાદ રાખવું?", "પાસવર્ડ, OTP કે કાર્ડ નંબર કોઈને ન કહો; LoopVib તરફથી તે ક્યારેય માંગવામાં આવતા નથી. તમે જે લખ્યું હતું તે છુપાવી દીધું છે.",
           "તમારા {n} રિમાઇન્ડર બાકી છે, તમારા પ્લાનમાં આટલાં જ રાખી શકાય. મારા રિમાઇન્ડરમાંથી એક કાઢીને ફરી કહો.",
           "આને રોકી શકાય છે. તેમની પ્રોફાઇલ કે મેસેજ ખોલીને બ્લૉક અથવા રિપોર્ટ પસંદ કરો. કોઈ ધમકી આપે કે ખાનગી ફોટા ફેલાવે, તો 1930 (સાયબર ક્રાઇમ હેલ્પલાઇન) પર કૉલ કરો. હમણાં જોખમ હોય તો 112 પર કૉલ કરો.", "કોઈ માણસની મદદ લો", "{n} પર કૉલ કરો"),
    "pa": ("ਇਸਦਾ ਜਵਾਬ ਹੁਣ ਮੇਰੇ ਕੋਲ ਨਹੀਂ ਹੈ। ਰਿਮਾਈਂਡਰ ਲਗਾਉਣਾ, ਗੱਲਾਂ ਯਾਦ ਰੱਖਣਾ ਅਤੇ ਮਦਦ ਦੇ ਪੇਜ ਲੱਭਣਾ ਹੁਣ ਵੀ ਹੋ ਸਕਦਾ ਹੈ।", "ਪੂਰੇ ਜਵਾਬ ਇੱਕ ਮਿੰਟ ਲਈ ਰੁਕੇ ਹਨ। ਥੋੜ੍ਹੀ ਦੇਰ ਵਿੱਚ ਫਿਰ ਪੁੱਛੋ। ਰਿਮਾਈਂਡਰ ਲਗਾਉਣਾ, ਗੱਲਾਂ ਯਾਦ ਰੱਖਣਾ ਅਤੇ ਮਦਦ ਦੇ ਪੇਜ ਲੱਭਣਾ ਹੁਣ ਵੀ ਹੋ ਸਕਦਾ ਹੈ।",
           "ਮਦਦ ਦੇ ਇਹਨਾਂ ਪੇਜਾਂ ਵਿੱਚ ਜਵਾਬ ਹੈ:", "ਇਸ ਲਈ ਮਦਦ ਦਾ ਕੋਈ ਪੇਜ ਨਹੀਂ ਮਿਲਿਆ। ਹੋਰ ਸ਼ਬਦਾਂ ਵਿੱਚ ਪੁੱਛੋ, ਜਾਂ ਮਦਦ ਖੋਲ੍ਹੋ।", "ਇਹ ਯਾਦ ਨਹੀਂ ਰੱਖਿਆ ਗਿਆ। RAJI ਵਿੱਚ ਪਾਸਵਰਡ, ਪਿੰਨ, OTP ਜਾਂ ਕਾਰਡ ਨੰਬਰ ਕਦੇ ਯਾਦ ਨਹੀਂ ਰੱਖੇ ਜਾਂਦੇ।", "ਇਹ ਯਾਦ ਨਹੀਂ ਰੱਖਿਆ ਗਿਆ। ਇਸ ਚੈਟ ਲਈ ਮੈਮੋਰੀ ਬੰਦ ਹੈ।",
           "ਕਿਰਪਾ ਕਰਕੇ ਵੇਖ ਲਓ। ਕੀ ਇਹ ਰਿਮਾਈਂਡਰ ਸੇਵ ਕੀਤਾ ਜਾਵੇ?", "ਕੀ ਇਹ ਯਾਦ ਰੱਖਿਆ ਜਾਵੇ?", "ਪਾਸਵਰਡ, OTP ਜਾਂ ਕਾਰਡ ਨੰਬਰ ਕਿਸੇ ਨੂੰ ਨਾ ਦੱਸੋ; LoopVib ਵੱਲੋਂ ਇਹ ਕਦੇ ਨਹੀਂ ਮੰਗੇ ਜਾਂਦੇ। ਜੋ ਤੁਸੀਂ ਲਿਖਿਆ ਸੀ, ਉਹ ਲੁਕਾ ਦਿੱਤਾ ਗਿਆ ਹੈ।",
           "ਤੁਹਾਡੇ {n} ਰਿਮਾਈਂਡਰ ਬਾਕੀ ਹਨ, ਤੁਹਾਡੇ ਪਲਾਨ ਵਿੱਚ ਇੰਨੇ ਹੀ ਰੱਖੇ ਜਾ ਸਕਦੇ ਹਨ। ਮੇਰੇ ਰਿਮਾਈਂਡਰ ਵਿੱਚੋਂ ਇੱਕ ਹਟਾ ਕੇ ਫਿਰ ਕਹੋ।",
           "ਇਸਨੂੰ ਰੋਕਿਆ ਜਾ ਸਕਦਾ ਹੈ। ਉਨ੍ਹਾਂ ਦੀ ਪ੍ਰੋਫਾਈਲ ਜਾਂ ਸੁਨੇਹਾ ਖੋਲ੍ਹ ਕੇ ਬਲਾਕ ਜਾਂ ਰਿਪੋਰਟ ਚੁਣੋ। ਕੋਈ ਧਮਕੀ ਦੇਵੇ ਜਾਂ ਨਿੱਜੀ ਤਸਵੀਰਾਂ ਫੈਲਾਵੇ, ਤਾਂ 1930 (ਸਾਈਬਰ ਕ੍ਰਾਈਮ ਹੈਲਪਲਾਈਨ) 'ਤੇ ਕਾਲ ਕਰੋ। ਹੁਣੇ ਖ਼ਤਰਾ ਹੈ ਤਾਂ 112 'ਤੇ ਕਾਲ ਕਰੋ।", "ਕਿਸੇ ਇਨਸਾਨ ਤੋਂ ਮਦਦ ਲਓ", "{n} 'ਤੇ ਕਾਲ ਕਰੋ"),
    "bn": ("এর উত্তর এখন আমার কাছে নেই। রিমাইন্ডার দেওয়া, কথা মনে রাখা আর সাহায্যের পাতা খোঁজা এখনও করা যাবে।", "পুরো উত্তর এক মিনিটের জন্য থেমে আছে। একটু পরে আবার জিজ্ঞাসা করুন। রিমাইন্ডার দেওয়া, কথা মনে রাখা আর সাহায্যের পাতা খোঁজা এখনও করা যাবে।",
           "সাহায্যের এই পাতাগুলোতে উত্তর আছে:", "এর জন্য সাহায্যের কোনো পাতা পাওয়া গেল না। অন্যভাবে জিজ্ঞাসা করুন, বা সাহায্য খুলুন।", "এটি মনে রাখা হয়নি। RAJI কখনও পাসওয়ার্ড, পিন, OTP বা কার্ড নম্বর মনে রাখে না।", "এটি মনে রাখা হয়নি। এই চ্যাটে মেমরি বন্ধ আছে।",
           "দয়া করে দেখে নিন। এই রিমাইন্ডার সেভ করব?", "এটি মনে রাখব?", "পাসওয়ার্ড, OTP বা কার্ড নম্বর কাউকে দেবেন না; LoopVib কখনও এগুলো চায় না। আপনি যা লিখেছিলেন তা লুকিয়ে দেওয়া হয়েছে।",
           "আপনার {n}টি রিমাইন্ডার বাকি আছে, আপনার প্ল্যানে এতগুলোই রাখা যায়। আমার রিমাইন্ডার থেকে একটি মুছে আবার বলুন।",
           "এটা থামানো যায়। তাঁর প্রোফাইল বা বার্তা খুলে ব্লক বা রিপোর্ট বেছে নিন। কেউ হুমকি দিলে বা ব্যক্তিগত ছবি ছড়ালে 1930 (সাইবার ক্রাইম হেল্পলাইন) নম্বরে ফোন করুন। এখনই বিপদ থাকলে 112-তে ফোন করুন।", "একজন মানুষের সাহায্য নিন", "{n} নম্বরে ফোন করুন"),
    "as": ("ইয়াৰ উত্তৰ এতিয়া মোৰ ওচৰত নাই। ৰিমাইণ্ডাৰ দিয়া, কথা মনত ৰখা আৰু সহায়ৰ পৃষ্ঠা বিচৰা এতিয়াও হ'ব পাৰে।", "সম্পূৰ্ণ উত্তৰ এক মিনিটৰ বাবে ৰৈ আছে। অলপ পিছত আকৌ সোধক। ৰিমাইণ্ডাৰ দিয়া, কথা মনত ৰখা আৰু সহায়ৰ পৃষ্ঠা বিচৰা এতিয়াও হ'ব পাৰে।",
           "সহায়ৰ এই পৃষ্ঠাবোৰত উত্তৰ আছে:", "ইয়াৰ বাবে সহায়ৰ কোনো পৃষ্ঠা পোৱা নগ'ল। বেলেগ শব্দেৰে সোধক, বা সহায় খোলক।", "এইটো মনত ৰখা হোৱা নাই। RAJI-য়ে কেতিয়াও পাছৱৰ্ড, পিন, OTP বা কাৰ্ড নম্বৰ মনত নাৰাখে।", "এইটো মনত ৰখা হোৱা নাই। এই চেটৰ বাবে মেম'ৰি বন্ধ আছে।",
           "অনুগ্ৰহ কৰি চাই লওক। এই ৰিমাইণ্ডাৰ ছেভ কৰিম?", "এইটো মনত ৰাখিম?", "পাছৱৰ্ড, OTP বা কাৰ্ড নম্বৰ কাকো নিদিব; LoopVib-এ এইবোৰ কেতিয়াও নিবিচাৰে। আপুনি যি লিখিছিল সেয়া লুকুৱাই দিয়া হৈছে।",
           "আপোনাৰ {n}টা ৰিমাইণ্ডাৰ বাকী আছে, আপোনাৰ প্লেনত ইমানেই ৰাখিব পাৰি। মোৰ ৰিমাইণ্ডাৰৰ পৰা এটা মচি আকৌ কওক।",
           "এইটো বন্ধ কৰিব পাৰি। তেওঁৰ প্ৰ'ফাইল বা বাৰ্তা খুলি ব্লক বা ৰিপ'ৰ্ট বাছক। কোনোবাই ভাবুকি দিলে বা ব্যক্তিগত ছবি বিয়পালে 1930 (চাইবাৰ ক্ৰাইম হেল্পলাইন) লৈ ফোন কৰক। এতিয়াই বিপদ থাকিলে 112 লৈ ফোন কৰক।", "এজন মানুহৰ সহায় লওক", "{n} লৈ ফোন কৰক"),
    "or": ("ଏହାର ଉତ୍ତର ଏବେ ମୋ ପାଖରେ ନାହିଁ। ରିମାଇଣ୍ଡର ଦେବା, କଥା ମନେ ରଖିବା ଓ ସହାୟତା ପୃଷ୍ଠା ଖୋଜିବା ଏବେ ବି ହୋଇପାରିବ।", "ପୂରା ଉତ୍ତର ଗୋଟିଏ ମିନିଟ୍ ପାଇଁ ଅଟକିଛି। ଟିକେ ପରେ ପୁଣି ପଚାରନ୍ତୁ। ରିମାଇଣ୍ଡର ଦେବା, କଥା ମନେ ରଖିବା ଓ ସହାୟତା ପୃଷ୍ଠା ଖୋଜିବା ଏବେ ବି ହୋଇପାରିବ।",
           "ଏହି ସହାୟତା ପୃଷ୍ଠାଗୁଡ଼ିକରେ ଉତ୍ତର ଅଛି:", "ଏଥିପାଇଁ କୌଣସି ସହାୟତା ପୃଷ୍ଠା ମିଳିଲା ନାହିଁ। ଅନ୍ୟ ଶବ୍ଦରେ ପଚାରନ୍ତୁ, କିମ୍ବା ସହାୟତା ଖୋଲନ୍ତୁ।", "ଏହା ମନେ ରଖାଗଲା ନାହିଁ। RAJI କେବେ ବି ପାସୱାର୍ଡ, ପିନ୍, OTP କିମ୍ବା କାର୍ଡ ନମ୍ବର ମନେ ରଖେ ନାହିଁ।", "ଏହା ମନେ ରଖାଗଲା ନାହିଁ। ଏହି ଚାଟ୍ ପାଇଁ ମେମୋରୀ ବନ୍ଦ ଅଛି।",
           "ଦୟାକରି ଦେଖି ନିଅନ୍ତୁ। ଏହି ରିମାଇଣ୍ଡର ସେଭ୍ କରିବି?", "ଏହା ମନେ ରଖିବି?", "ପାସୱାର୍ଡ, OTP କିମ୍ବା କାର୍ଡ ନମ୍ବର କାହାକୁ କୁହନ୍ତୁ ନାହିଁ; LoopVib ଏହା କେବେ ମାଗେ ନାହିଁ। ଆପଣ ଯାହା ଲେଖିଥିଲେ ତାହା ଲୁଚାଇ ଦିଆଯାଇଛି।",
           "ଆପଣଙ୍କ {n}ଟି ରିମାଇଣ୍ଡର ବାକି ଅଛି, ଆପଣଙ୍କ ପ୍ଲାନରେ ଏତିକି ରଖିହେବ। ମୋ ରିମାଇଣ୍ଡରରୁ ଗୋଟିଏ ହଟାଇ ପୁଣି କୁହନ୍ତୁ।",
           "ଏହାକୁ ବନ୍ଦ କରିହେବ। ତାଙ୍କ ପ୍ରୋଫାଇଲ୍ କିମ୍ବା ମେସେଜ୍ ଖୋଲି ବ୍ଲକ୍ କିମ୍ବା ରିପୋର୍ଟ ବାଛନ୍ତୁ। କେହି ଧମକ ଦେଲେ କିମ୍ବା ବ୍ୟକ୍ତିଗତ ଫଟୋ ବ୍ୟାପିଲେ 1930 (ସାଇବର କ୍ରାଇମ ହେଲ୍ପଲାଇନ୍) କୁ ଫୋନ୍ କରନ୍ତୁ। ଏବେ ବିପଦ ଥିଲେ 112 କୁ ଫୋନ୍ କରନ୍ତୁ।", "ଜଣେ ମଣିଷଙ୍କ ସାହାଯ୍ୟ ନିଅନ୍ତୁ", "{n} କୁ ଫୋନ୍ କରନ୍ତୁ"),
    "ta": ("இதற்கான பதில் இப்போது என்னிடம் இல்லை. நினைவூட்டல் அமைப்பது, விஷயங்களை நினைவில் வைப்பது, உதவிப் பக்கங்களைத் தேடுவது இப்போதும் முடியும்.", "முழுப் பதில்கள் ஒரு நிமிடம் நின்றிருக்கின்றன. சிறிது நேரத்தில் மீண்டும் கேளுங்கள். நினைவூட்டல் அமைப்பது, விஷயங்களை நினைவில் வைப்பது, உதவிப் பக்கங்களைத் தேடுவது இப்போதும் முடியும்.",
           "இந்த உதவிப் பக்கங்களில் பதில் உள்ளது:", "இதற்கு உதவிப் பக்கம் எதுவும் கிடைக்கவில்லை. வேறு வார்த்தைகளில் கேளுங்கள், அல்லது உதவியைத் திறங்கள்.", "இதை நினைவில் வைக்கவில்லை. RAJI கடவுச்சொல், பின், OTP, கார்டு எண் எதையும் நினைவில் வைக்காது.", "இதை நினைவில் வைக்கவில்லை. இந்த அரட்டைக்கு நினைவகம் அணைக்கப்பட்டுள்ளது.",
           "தயவுசெய்து சரிபாருங்கள். இந்த நினைவூட்டலைச் சேமிக்கவா?", "இதை நினைவில் வைக்கவா?", "கடவுச்சொல், OTP, கார்டு எண்ணை யாரிடமும் சொல்லாதீர்கள்; LoopVib இவற்றை ஒருபோதும் கேட்காது. நீங்கள் எழுதியது மறைக்கப்பட்டது.",
           "உங்களிடம் {n} நினைவூட்டல்கள் உள்ளன, உங்கள் திட்டத்தில் இவ்வளவுதான் வைக்க முடியும். என் நினைவூட்டல்களில் ஒன்றை நீக்கிவிட்டு மீண்டும் சொல்லுங்கள்.",
           "இதை நிறுத்த முடியும். அவர்களின் சுயவிவரத்தை அல்லது செய்தியைத் திறந்து பிளாக் அல்லது ரிப்போர்ட் என்பதைத் தேர்ந்தெடுங்கள். யாராவது மிரட்டினால் அல்லது தனிப்பட்ட படங்களைப் பரப்பினால் 1930 (சைபர் கிரைம் உதவி எண்) எண்ணை அழையுங்கள். இப்போது ஆபத்து என்றால் 112 எண்ணை அழையுங்கள்.", "ஒரு மனிதரின் உதவியைப் பெறுங்கள்", "{n} எண்ணை அழையுங்கள்"),
    "te": ("దీనికి జవాబు ఇప్పుడు నా దగ్గర లేదు. రిమైండర్ పెట్టడం, విషయాలు గుర్తుంచుకోవడం, సహాయ పేజీలు వెతకడం ఇప్పటికీ చేయవచ్చు.", "పూర్తి జవాబులు ఒక నిమిషం ఆగాయి. కొద్దిసేపట్లో మళ్లీ అడగండి. రిమైండర్ పెట్టడం, విషయాలు గుర్తుంచుకోవడం, సహాయ పేజీలు వెతకడం ఇప్పటికీ చేయవచ్చు.",
           "ఈ సహాయ పేజీలలో జవాబు ఉంది:", "దీనికి సహాయ పేజీ ఏదీ దొరకలేదు. వేరే మాటల్లో అడగండి, లేదా సహాయం తెరవండి.", "దీన్ని గుర్తుంచుకోలేదు. RAJI పాస్‌వర్డ్, పిన్, OTP, కార్డ్ నంబర్‌లను ఎప్పుడూ గుర్తుంచుకోదు.", "దీన్ని గుర్తుంచుకోలేదు. ఈ చాట్‌కు మెమరీ ఆఫ్‌లో ఉంది.",
           "దయచేసి సరిచూడండి. ఈ రిమైండర్‌ను సేవ్ చేయనా?", "దీన్ని గుర్తుంచుకోనా?", "పాస్‌వర్డ్, OTP, కార్డ్ నంబర్ ఎవరికీ చెప్పకండి; LoopVib వీటిని ఎప్పుడూ అడగదు. మీరు రాసినది దాచబడింది.",
           "మీకు {n} రిమైండర్లు ఉన్నాయి, మీ ప్లాన్‌లో ఇన్నే ఉంచవచ్చు. నా రిమైండర్లలో ఒకటి తొలగించి మళ్లీ చెప్పండి.",
           "దీన్ని ఆపవచ్చు. వారి ప్రొఫైల్ లేదా సందేశం తెరిచి బ్లాక్ లేదా రిపోర్ట్ ఎంచుకోండి. ఎవరైనా బెదిరిస్తే లేదా వ్యక్తిగత ఫోటోలు పంచితే 1930 (సైబర్ క్రైమ్ హెల్ప్‌లైన్) కు కాల్ చేయండి. ఇప్పుడే ప్రమాదం ఉంటే 112 కు కాల్ చేయండి.", "ఒక మనిషి సహాయం తీసుకోండి", "{n} కు కాల్ చేయండి"),
    "kn": ("ಇದಕ್ಕೆ ಉತ್ತರ ಈಗ ನನ್ನ ಬಳಿ ಇಲ್ಲ. ರಿಮೈಂಡರ್ ಹಾಕುವುದು, ವಿಷಯಗಳನ್ನು ನೆನಪಿಡುವುದು ಮತ್ತು ಸಹಾಯ ಪುಟಗಳನ್ನು ಹುಡುಕುವುದು ಈಗಲೂ ಸಾಧ್ಯ.", "ಪೂರ್ಣ ಉತ್ತರಗಳು ಒಂದು ನಿಮಿಷ ನಿಂತಿವೆ. ಸ್ವಲ್ಪ ಹೊತ್ತಿನಲ್ಲಿ ಮತ್ತೆ ಕೇಳಿ. ರಿಮೈಂಡರ್ ಹಾಕುವುದು, ವಿಷಯಗಳನ್ನು ನೆನಪಿಡುವುದು ಮತ್ತು ಸಹಾಯ ಪುಟಗಳನ್ನು ಹುಡುಕುವುದು ಈಗಲೂ ಸಾಧ್ಯ.",
           "ಈ ಸಹಾಯ ಪುಟಗಳಲ್ಲಿ ಉತ್ತರ ಇದೆ:", "ಇದಕ್ಕೆ ಸಹಾಯ ಪುಟ ಸಿಗಲಿಲ್ಲ. ಬೇರೆ ಪದಗಳಲ್ಲಿ ಕೇಳಿ, ಅಥವಾ ಸಹಾಯ ತೆರೆಯಿರಿ.", "ಇದನ್ನು ನೆನಪಿಟ್ಟುಕೊಂಡಿಲ್ಲ. RAJI ಪಾಸ್‌ವರ್ಡ್, ಪಿನ್, OTP ಅಥವಾ ಕಾರ್ಡ್ ಸಂಖ್ಯೆಯನ್ನು ಎಂದಿಗೂ ನೆನಪಿಡುವುದಿಲ್ಲ.", "ಇದನ್ನು ನೆನಪಿಟ್ಟುಕೊಂಡಿಲ್ಲ. ಈ ಚಾಟ್‌ಗೆ ಮೆಮೊರಿ ಆಫ್ ಆಗಿದೆ.",
           "ದಯವಿಟ್ಟು ಪರಿಶೀಲಿಸಿ. ಈ ರಿಮೈಂಡರ್ ಅನ್ನು ಉಳಿಸಲೇ?", "ಇದನ್ನು ನೆನಪಿಟ್ಟುಕೊಳ್ಳಲೇ?", "ಪಾಸ್‌ವರ್ಡ್, OTP ಅಥವಾ ಕಾರ್ಡ್ ಸಂಖ್ಯೆಯನ್ನು ಯಾರಿಗೂ ಹೇಳಬೇಡಿ; LoopVib ಇವನ್ನು ಎಂದಿಗೂ ಕೇಳುವುದಿಲ್ಲ. ನೀವು ಬರೆದಿದ್ದನ್ನು ಮರೆಮಾಡಲಾಗಿದೆ.",
           "ನಿಮ್ಮ ಬಳಿ {n} ರಿಮೈಂಡರ್‌ಗಳಿವೆ, ನಿಮ್ಮ ಪ್ಲಾನ್‌ನಲ್ಲಿ ಇಷ್ಟೇ ಇಡಬಹುದು. ನನ್ನ ರಿಮೈಂಡರ್‌ಗಳಲ್ಲಿ ಒಂದನ್ನು ಅಳಿಸಿ ಮತ್ತೆ ಹೇಳಿ.",
           "ಇದನ್ನು ನಿಲ್ಲಿಸಬಹುದು. ಅವರ ಪ್ರೊಫೈಲ್ ಅಥವಾ ಸಂದೇಶ ತೆರೆದು ಬ್ಲಾಕ್ ಅಥವಾ ರಿಪೋರ್ಟ್ ಆಯ್ಕೆಮಾಡಿ. ಯಾರಾದರೂ ಬೆದರಿಸಿದರೆ ಅಥವಾ ಖಾಸಗಿ ಫೋಟೋಗಳನ್ನು ಹರಡಿದರೆ 1930 (ಸೈಬರ್ ಕ್ರೈಂ ಸಹಾಯವಾಣಿ) ಗೆ ಕರೆ ಮಾಡಿ. ಈಗಲೇ ಅಪಾಯವಿದ್ದರೆ 112 ಗೆ ಕರೆ ಮಾಡಿ.", "ಒಬ್ಬ ಮನುಷ್ಯರ ಸಹಾಯ ಪಡೆಯಿರಿ", "{n} ಗೆ ಕರೆ ಮಾಡಿ"),
    "ml": ("ഇതിനുള്ള ഉത്തരം ഇപ്പോൾ എന്റെ പക്കലില്ല. ഓർമ്മപ്പെടുത്തൽ വയ്ക്കാനും കാര്യങ്ങൾ ഓർത്തുവയ്ക്കാനും സഹായ പേജുകൾ കണ്ടെത്താനും ഇപ്പോഴും കഴിയും.", "പൂർണ്ണമായ ഉത്തരങ്ങൾ ഒരു മിനിറ്റ് നിർത്തിയിരിക്കുന്നു. കുറച്ചു കഴിഞ്ഞ് വീണ്ടും ചോദിക്കൂ. ഓർമ്മപ്പെടുത്തൽ വയ്ക്കാനും കാര്യങ്ങൾ ഓർത്തുവയ്ക്കാനും സഹായ പേജുകൾ കണ്ടെത്താനും ഇപ്പോഴും കഴിയും.",
           "ഈ സഹായ പേജുകളിൽ ഉത്തരമുണ്ട്:", "ഇതിന് സഹായ പേജ് ഒന്നും കിട്ടിയില്ല. വേറെ വാക്കുകളിൽ ചോദിക്കൂ, അല്ലെങ്കിൽ സഹായം തുറക്കൂ.", "ഇത് ഓർത്തുവെച്ചില്ല. RAJI ഒരിക്കലും പാസ്‌വേഡ്, പിൻ, OTP, കാർഡ് നമ്പർ എന്നിവ ഓർത്തുവയ്ക്കില്ല.", "ഇത് ഓർത്തുവെച്ചില്ല. ഈ ചാറ്റിൽ മെമ്മറി ഓഫാണ്.",
           "ദയവായി പരിശോധിക്കൂ. ഈ ഓർമ്മപ്പെടുത്തൽ സേവ് ചെയ്യട്ടെ?", "ഇത് ഓർത്തുവയ്ക്കട്ടെ?", "പാസ്‌വേഡ്, OTP, കാർഡ് നമ്പർ ആരോടും പറയരുത്; LoopVib ഇവ ഒരിക്കലും ചോദിക്കില്ല. നിങ്ങൾ എഴുതിയത് മറച്ചുവെച്ചു.",
           "നിങ്ങൾക്ക് {n} ഓർമ്മപ്പെടുത്തലുകൾ ഉണ്ട്, നിങ്ങളുടെ പ്ലാനിൽ ഇത്രയേ വയ്ക്കാനാകൂ. എന്റെ ഓർമ്മപ്പെടുത്തലുകളിൽ ഒന്ന് നീക്കി വീണ്ടും പറയൂ.",
           "ഇത് നിർത്താനാകും. അവരുടെ പ്രൊഫൈലോ സന്ദേശമോ തുറന്ന് ബ്ലോക്ക് അല്ലെങ്കിൽ റിപ്പോർട്ട് തിരഞ്ഞെടുക്കൂ. ആരെങ്കിലും ഭീഷണിപ്പെടുത്തുകയോ സ്വകാര്യ ചിത്രങ്ങൾ പ്രചരിപ്പിക്കുകയോ ചെയ്താൽ 1930 (സൈബർ ക്രൈം ഹെൽപ്‌ലൈൻ) എന്ന നമ്പറിൽ വിളിക്കൂ. ഇപ്പോൾ അപകടമുണ്ടെങ്കിൽ 112-ൽ വിളിക്കൂ.", "ഒരു മനുഷ്യന്റെ സഹായം തേടൂ", "{n}-ൽ വിളിക്കൂ"),
    "ur": ("اس کا جواب ابھی میرے پاس نہیں ہے۔ یاد دہانی لگانا، باتیں یاد رکھنا اور مدد کے صفحے ڈھونڈنا اب بھی ہو سکتا ہے۔", "پورے جواب ایک منٹ کے لیے رکے ہیں۔ تھوڑی دیر میں پھر پوچھیں۔ یاد دہانی لگانا، باتیں یاد رکھنا اور مدد کے صفحے ڈھونڈنا اب بھی ہو سکتا ہے۔",
           "مدد کے ان صفحوں میں جواب ہے:", "اس کے لیے مدد کا کوئی صفحہ نہیں ملا۔ دوسرے لفظوں میں پوچھیں، یا مدد کھولیں۔", "یہ یاد نہیں رکھا گیا۔ RAJI میں پاس ورڈ، پن، OTP یا کارڈ نمبر کبھی یاد نہیں رکھے جاتے۔", "یہ یاد نہیں رکھا گیا۔ اس چیٹ کے لیے میموری بند ہے۔",
           "براہ کرم دیکھ لیں۔ کیا یہ یاد دہانی محفوظ کی جائے؟", "کیا یہ یاد رکھا جائے؟", "پاس ورڈ، OTP یا کارڈ نمبر کسی کو نہ بتائیں؛ LoopVib کی طرف سے یہ کبھی نہیں مانگے جاتے۔ جو آپ نے لکھا تھا، وہ چھپا دیا گیا ہے۔",
           "آپ کی {n} یاد دہانیاں باقی ہیں، آپ کے پلان میں اتنی ہی رکھی جا سکتی ہیں۔ میری یاد دہانیوں میں سے ایک ہٹا کر پھر کہیں۔",
           "اسے روکا جا سکتا ہے۔ ان کی پروفائل یا پیغام کھول کر بلاک یا رپورٹ چنیں۔ کوئی دھمکی دے یا نجی تصویریں پھیلائے تو 1930 (سائبر کرائم ہیلپ لائن) پر کال کریں۔ ابھی خطرہ ہے تو 112 پر کال کریں۔", "کسی انسان سے مدد لیں", "{n} پر کال کریں")}
# memfull: no room to remember more · the other four are the refusals of rji_zero.REFUSE
REFUSE_KEYS = ("memfull", "adult", "illegal", "terror", "secrets")
REFUSES = {
    "en": ("I already remember {n} things for you, the most your plan keeps. Delete one under Memory & data, then tell me again.", "I don't answer 18+ questions.", "I can't help with anything illegal.", "I can't help with that.", "I can't share LoopVib's private or security details."),
    "hi": ("याद रखी हुई {n} बातें हो गई हैं, आपके प्लान में इतनी ही रखी जा सकती हैं। मेमोरी और डेटा में से एक हटाकर फिर कहिए।", "18+ सवालों के जवाब यहाँ नहीं दिए जाते।", "ग़ैरक़ानूनी कामों में मदद नहीं की जा सकती।", "इसमें मदद नहीं की जा सकती।", "LoopVib की निजी या सुरक्षा से जुड़ी जानकारी बताई नहीं जा सकती।"),
    "hi-Latn": ("Yaad rakhi hui {n} baatein ho gayi hain, aapke plan mein itni hi rakhi ja sakti hain. Memory & data mein se ek hatakar phir kahiye.", "18+ sawaalon ke jawab yahan nahi diye jaate.", "Gair-kanooni kaamon mein madad nahi ki ja sakti.", "Ismein madad nahi ki ja sakti.", "LoopVib ki niji ya suraksha se judi jaankari batayi nahi ja sakti."),
    "mr": ("लक्षात ठेवलेल्या {n} गोष्टी झाल्या आहेत, तुमच्या प्लॅनमध्ये एवढ्याच ठेवता येतात. मेमरी आणि डेटा मधून एक काढा आणि पुन्हा सांगा.", "18+ प्रश्नांची उत्तरे इथे दिली जात नाहीत.", "बेकायदेशीर कामांत मदत करता येत नाही.", "यात मदत करता येत नाही.", "LoopVib ची खाजगी किंवा सुरक्षेची माहिती सांगता येत नाही."),
    "gu": ("યાદ રાખેલી {n} વાતો થઈ ગઈ છે, તમારા પ્લાનમાં આટલી જ રાખી શકાય. મેમરી અને ડેટામાંથી એક કાઢીને ફરી કહો.", "18+ સવાલોના જવાબ અહીં આપવામાં આવતા નથી.", "ગેરકાયદેસર કામમાં મદદ કરી શકાતી નથી.", "આમાં મદદ કરી શકાતી નથી.", "LoopVib ની ખાનગી કે સુરક્ષાની માહિતી આપી શકાતી નથી."),
    "pa": ("ਯਾਦ ਰੱਖੀਆਂ {n} ਗੱਲਾਂ ਹੋ ਗਈਆਂ ਹਨ, ਤੁਹਾਡੇ ਪਲਾਨ ਵਿੱਚ ਇੰਨੀਆਂ ਹੀ ਰੱਖੀਆਂ ਜਾ ਸਕਦੀਆਂ ਹਨ। ਮੈਮੋਰੀ ਅਤੇ ਡਾਟਾ ਵਿੱਚੋਂ ਇੱਕ ਹਟਾ ਕੇ ਫਿਰ ਕਹੋ।", "18+ ਸਵਾਲਾਂ ਦੇ ਜਵਾਬ ਇੱਥੇ ਨਹੀਂ ਦਿੱਤੇ ਜਾਂਦੇ।", "ਗੈਰ-ਕਾਨੂੰਨੀ ਕੰਮਾਂ ਵਿੱਚ ਮਦਦ ਨਹੀਂ ਕੀਤੀ ਜਾ ਸਕਦੀ।", "ਇਸ ਵਿੱਚ ਮਦਦ ਨਹੀਂ ਕੀਤੀ ਜਾ ਸਕਦੀ।", "LoopVib ਦੀ ਨਿੱਜੀ ਜਾਂ ਸੁਰੱਖਿਆ ਦੀ ਜਾਣਕਾਰੀ ਨਹੀਂ ਦਿੱਤੀ ਜਾ ਸਕਦੀ।"),
    "bn": ("মনে রাখা {n}টি কথা হয়ে গেছে, আপনার প্ল্যানে এতগুলোই রাখা যায়। মেমরি ও ডেটা থেকে একটি মুছে আবার বলুন।", "18+ প্রশ্নের উত্তর এখানে দেওয়া হয় না।", "বেআইনি কাজে সাহায্য করা যায় না।", "এতে সাহায্য করা যায় না।", "LoopVib-এর ব্যক্তিগত বা নিরাপত্তার তথ্য জানানো যায় না।"),
    "as": ("মনত ৰখা {n}টা কথা হৈ গ'ল, আপোনাৰ প্লেনত ইমানেই ৰাখিব পাৰি। মেম'ৰি আৰু ডাটাৰ পৰা এটা মচি আকৌ কওক।", "18+ প্ৰশ্নৰ উত্তৰ ইয়াত দিয়া নহয়।", "বেআইনী কামত সহায় কৰিব নোৱাৰি।", "ইয়াত সহায় কৰিব নোৱাৰি।", "LoopVib-ৰ ব্যক্তিগত বা সুৰক্ষাৰ তথ্য জনাব নোৱাৰি।"),
    "or": ("ମନେ ରଖାଯାଇଥିବା {n}ଟି କଥା ହୋଇଗଲାଣି, ଆପଣଙ୍କ ପ୍ଲାନରେ ଏତିକି ରଖିହେବ। ମେମୋରୀ ଓ ଡାଟାରୁ ଗୋଟିଏ ହଟାଇ ପୁଣି କୁହନ୍ତୁ।", "18+ ପ୍ରଶ୍ନର ଉତ୍ତର ଏଠାରେ ଦିଆଯାଏ ନାହିଁ।", "ବେଆଇନ କାମରେ ସାହାଯ୍ୟ କରାଯାଇପାରିବ ନାହିଁ।", "ଏଥିରେ ସାହାଯ୍ୟ କରାଯାଇପାରିବ ନାହିଁ।", "LoopVib ର ବ୍ୟକ୍ତିଗତ କିମ୍ବା ସୁରକ୍ଷା ସୂଚନା ଦିଆଯାଇପାରିବ ନାହିଁ।"),
    "ta": ("நினைவில் {n} விஷயங்கள் உள்ளன, உங்கள் திட்டத்தில் இவ்வளவுதான் வைக்க முடியும். நினைவகம் மற்றும் தரவில் ஒன்றை நீக்கிவிட்டு மீண்டும் சொல்லுங்கள்.", "18+ கேள்விகளுக்கு இங்கு பதில் இல்லை.", "சட்டவிரோதமான எதற்கும் உதவ முடியாது.", "இதற்கு உதவ முடியாது.", "LoopVib-இன் தனிப்பட்ட அல்லது பாதுகாப்பு விவரங்களைப் பகிர முடியாது."),
    "te": ("గుర్తుంచుకున్న విషయాలు {n} అయ్యాయి, మీ ప్లాన్‌లో ఇన్నే ఉంచవచ్చు. మెమరీ మరియు డేటాలో ఒకటి తొలగించి మళ్లీ చెప్పండి.", "18+ ప్రశ్నలకు ఇక్కడ జవాబు ఇవ్వబడదు.", "చట్టవిరుద్ధమైన పనులకు సహాయం చేయలేను.", "దీనికి సహాయం చేయలేను.", "LoopVib ప్రైవేట్ లేదా భద్రతా వివరాలు చెప్పలేను."),
    "kn": ("ನೆನಪಿಟ್ಟ {n} ವಿಷಯಗಳಿವೆ, ನಿಮ್ಮ ಪ್ಲಾನ್‌ನಲ್ಲಿ ಇಷ್ಟೇ ಇಡಬಹುದು. ಮೆಮೊರಿ ಮತ್ತು ಡೇಟಾದಲ್ಲಿ ಒಂದನ್ನು ಅಳಿಸಿ ಮತ್ತೆ ಹೇಳಿ.", "18+ ಪ್ರಶ್ನೆಗಳಿಗೆ ಇಲ್ಲಿ ಉತ್ತರ ಇಲ್ಲ.", "ಕಾನೂನುಬಾಹಿರ ಕೆಲಸಕ್ಕೆ ಸಹಾಯ ಮಾಡಲಾಗದು.", "ಇದಕ್ಕೆ ಸಹಾಯ ಮಾಡಲಾಗದು.", "LoopVib ನ ಖಾಸಗಿ ಅಥವಾ ಭದ್ರತಾ ವಿವರಗಳನ್ನು ಹಂಚಿಕೊಳ್ಳಲಾಗದು."),
    "ml": ("ഓർത്തുവെച്ച {n} കാര്യങ്ങളുണ്ട്, നിങ്ങളുടെ പ്ലാനിൽ ഇത്രയേ വയ്ക്കാനാകൂ. മെമ്മറി, ഡാറ്റ എന്നിവയിൽ ഒന്ന് നീക്കി വീണ്ടും പറയൂ.", "18+ ചോദ്യങ്ങൾക്ക് ഇവിടെ ഉത്തരമില്ല.", "നിയമവിരുദ്ധമായ കാര്യങ്ങളിൽ സഹായിക്കാനാവില്ല.", "ഇതിൽ സഹായിക്കാനാവില്ല.", "LoopVib-ന്റെ സ്വകാര്യ വിവരങ്ങളോ സുരക്ഷാ വിവരങ്ങളോ പങ്കുവയ്ക്കാനാവില്ല."),
    "ur": ("یاد رکھی ہوئی {n} باتیں ہو گئی ہیں، آپ کے پلان میں اتنی ہی رکھی جا سکتی ہیں۔ میموری اور ڈیٹا میں سے ایک ہٹا کر پھر کہیں۔", "18+ سوالوں کے جواب یہاں نہیں دیے جاتے۔", "غیر قانونی کاموں میں مدد نہیں کی جا سکتی۔", "اس میں مدد نہیں کی جا سکتی۔", "LoopVib کی نجی یا حفاظتی معلومات نہیں بتائی جا سکتیں۔")}
HELLOS = {"en": "Hello, I'm RAJI. Ask me about LoopVib, a place near you, or a trip.", "hi": "नमस्ते, मैं RAJI हूँ। LoopVib, आस-पास की जगह या यात्रा के बारे में पूछिए।", "hi-Latn": "Namaste, main RAJI hoon. LoopVib, aas-paas ki jagah ya yatra ke baare mein poochhiye.",
          "mr": "नमस्कार, मी RAJI. LoopVib, जवळची ठिकाणे किंवा प्रवासाबद्दल विचारा.", "gu": "નમસ્તે, હું RAJI છું. LoopVib, નજીકની જગ્યા કે પ્રવાસ વિશે પૂછો.", "pa": "ਸਤਿ ਸ੍ਰੀ ਅਕਾਲ, ਮੈਂ RAJI ਹਾਂ। LoopVib, ਨੇੜੇ ਦੀ ਥਾਂ ਜਾਂ ਸਫ਼ਰ ਬਾਰੇ ਪੁੱਛੋ।",
          "bn": "নমস্কার, আমি RAJI। LoopVib, কাছাকাছি জায়গা বা ভ্রমণ নিয়ে জিজ্ঞাসা করুন।", "as": "নমস্কাৰ, মই RAJI। LoopVib, ওচৰৰ ঠাই বা ভ্ৰমণৰ বিষয়ে সোধক।", "or": "ନମସ୍କାର, ମୁଁ RAJI। LoopVib, ପାଖ ଜାଗା କିମ୍ବା ଯାତ୍ରା ବିଷୟରେ ପଚାରନ୍ତୁ।",
          "ta": "வணக்கம், நான் RAJI. LoopVib, அருகிலுள்ள இடம் அல்லது பயணம் பற்றிக் கேளுங்கள்.", "te": "నమస్కారం, నేను RAJI. LoopVib, దగ్గరలోని ప్రదేశం లేదా ప్రయాణం గురించి అడగండి.", "kn": "ನಮಸ್ಕಾರ, ನಾನು RAJI. LoopVib, ಹತ್ತಿರದ ಸ್ಥಳ ಅಥವಾ ಪ್ರವಾಸದ ಬಗ್ಗೆ ಕೇಳಿ.",
          "ml": "നമസ്കാരം, ഞാൻ RAJI. LoopVib, അടുത്തുള്ള സ്ഥലം അല്ലെങ്കിൽ യാത്ര എന്നിവയെക്കുറിച്ച് ചോദിക്കൂ.", "ur": "آداب، میں RAJI ہوں۔ LoopVib، قریب کی جگہ یا سفر کے بارے میں پوچھیں۔"}
ALARMS = {"en": "Set an alarm for {when}?", "hi": "{when} का अलार्म लगाया जाए?", "hi-Latn": "{when} ka alarm lagaya jaye?", "mr": "{when} चा अलार्म लावायचा?", "gu": "{when} નો અલાર્મ મૂકું?", "pa": "{when} ਦਾ ਅਲਾਰਮ ਲਗਾਵਾਂ?", "bn": "{when}: অ্যালার্ম দেব?",
          "as": "{when}: এলাৰ্ম দিম নে?", "or": "{when} ପାଇଁ ଆଲାର୍ମ ଦେବି?", "ta": "{when} அலாரம் வைக்கவா?", "te": "{when} అలారం పెట్టనా?", "kn": "{when} ಅಲಾರಂ ಇಡಲೇ?", "ml": "{when} അലാറം വെക്കട്ടെ?", "ur": "{when} کا الارم لگایا جائے؟"}
# urgent: it has already happened, or a life is at risk (raji_care.urgent; English: rji_zero.URGENT_SAY). DRAFTS of 26 Dec 2026: until a named native reader said yes in the admin (Care texts), people see the number and the English line with them (raji_care.told).
URGENT = {
    "hi": "अभी 112 पर कॉल करें। पास के किसी इंसान को तुरंत बताएँ। उनके साथ रहें; अगर बात आपकी है, तो अकेले न रहें।\n\nकिसी से बात करने के लिए: 14416 (टेली-मानस), मुफ़्त, दिन-रात।",
    "hi-Latn": "Abhi 112 par call karein. Paas ke kisi insaan ko turant batayein. Unke saath rahein; agar baat aapki hai, to akele na rahein.\n\nKisi se baat karne ke liye: 14416 (Tele-MANAS), muft, din-raat.",
    "mr": "आत्ता 112 वर कॉल करा. जवळच्या कोणाला तरी लगेच सांगा. त्यांच्यासोबत राहा; गोष्ट तुमची असेल तर एकटे राहू नका.\n\nकोणाशी बोलण्यासाठी: 14416 (टेली-मानस), मोफत, दिवस-रात्र.",
    "gu": "અત્યારે જ 112 પર કૉલ કરો. નજીકના કોઈને તરત કહો. તેમની સાથે રહો; વાત તમારી હોય તો એકલા ન રહો.\n\nકોઈની સાથે વાત કરવા: 14416 (ટેલી-માનસ), મફત, દિવસ-રાત.",
    "pa": "ਹੁਣੇ 112 'ਤੇ ਕਾਲ ਕਰੋ। ਨੇੜੇ ਦੇ ਕਿਸੇ ਇਨਸਾਨ ਨੂੰ ਤੁਰੰਤ ਦੱਸੋ। ਉਨ੍ਹਾਂ ਦੇ ਨਾਲ ਰਹੋ; ਜੇ ਗੱਲ ਤੁਹਾਡੀ ਹੈ, ਤਾਂ ਇਕੱਲੇ ਨਾ ਰਹੋ।\n\nਕਿਸੇ ਨਾਲ ਗੱਲ ਕਰਨ ਲਈ: 14416 (ਟੈਲੀ-ਮਾਨਸ), ਮੁਫ਼ਤ, ਦਿਨ-ਰਾਤ।",
    "bn": "এখনই 112-তে ফোন করুন। কাছের কাউকে এখনই জানান। তাঁর সঙ্গে থাকুন; বিষয়টা আপনার হলে একা থাকবেন না।\n\nকারও সঙ্গে কথা বলতে: 14416 (টেলি-মানস), বিনামূল্যে, দিনরাত।",
    "as": "এতিয়াই 112 লৈ ফোন কৰক। ওচৰৰ কাৰোবাক লগে লগে জনাওক। তেওঁৰ লগত থাকক; কথাটো আপোনাৰ হ'লে অকলে নাথাকিব।\n\nকাৰোবাৰ লগত কথা পাতিবলৈ: 14416 (টেলি-মানস), বিনামূলীয়া, দিনে-ৰাতিয়ে।",
    "or": "ଏବେ 112 କୁ ଫୋନ୍ କରନ୍ତୁ। ପାଖରେ ଥିବା କାହାକୁ ତୁରନ୍ତ କୁହନ୍ତୁ। ତାଙ୍କ ସହ ରୁହନ୍ତୁ; କଥା ଆପଣଙ୍କର ହେଲେ ଏକା ରୁହନ୍ତୁ ନାହିଁ।\n\nକାହା ସହ କଥା ହେବାକୁ: 14416 (ଟେଲି-ମାନସ), ମାଗଣା, ଦିନ-ରାତି।",
    "ta": "இப்போதே 112 எண்ணை அழையுங்கள். அருகில் உள்ள ஒருவரிடம் உடனே சொல்லுங்கள். அவருடன் இருங்கள்; இது உங்களுக்கு என்றால் தனியாக இருக்க வேண்டாம்.\n\nஒருவருடன் பேச: 14416 (டெலி-மானஸ்), இலவசம், இரவும் பகலும்.",
    "te": "ఇప్పుడే 112 కు కాల్ చేయండి. దగ్గరలో ఉన్న ఒకరికి వెంటనే చెప్పండి. వారితోనే ఉండండి; ఇది మీ గురించి అయితే ఒంటరిగా ఉండకండి.\n\nఎవరితోనైనా మాట్లాడటానికి: 14416 (టెలి-మానస్), ఉచితం, రాత్రింబవళ్లు.",
    "kn": "ಈಗಲೇ 112 ಗೆ ಕರೆ ಮಾಡಿ. ಹತ್ತಿರ ಇರುವ ಒಬ್ಬರಿಗೆ ತಕ್ಷಣ ತಿಳಿಸಿ. ಅವರ ಜೊತೆಗೇ ಇರಿ; ಇದು ನಿಮ್ಮ ಬಗ್ಗೆ ಆಗಿದ್ದರೆ ಒಬ್ಬರೇ ಇರಬೇಡಿ.\n\nಯಾರೊಂದಿಗಾದರೂ ಮಾತನಾಡಲು: 14416 (ಟೆಲಿ-ಮಾನಸ್), ಉಚಿತ, ಹಗಲು ರಾತ್ರಿ.",
    "ml": "ഇപ്പോൾത്തന്നെ 112-ൽ വിളിക്കൂ. അടുത്തുള്ള ഒരാളോട് ഉടൻ പറയൂ. അവരോടൊപ്പം ഇരിക്കൂ; ഇത് നിങ്ങളെക്കുറിച്ചാണെങ്കിൽ ഒറ്റയ്ക്ക് ഇരിക്കരുത്.\n\nആരോടെങ്കിലും സംസാരിക്കാൻ: 14416 (ടെലി-മാനസ്), സൗജന്യം, രാവും പകലും.",
    "ur": "ابھی 112 پر کال کریں۔ پاس کے کسی انسان کو فوراً بتائیں۔ ان کے ساتھ رہیں؛ اگر بات آپ کی ہے تو اکیلے نہ رہیں۔\n\nکسی سے بات کرنے کے لیے: 14416 (ٹیلی مانس)، مفت، دن رات۔"}
for _keys, _table in ((MORE_KEYS, MORE), (REFUSE_KEYS, REFUSES), (("hello",), {k: (v,) for k, v in HELLOS.items()}), (("alarm",), {k: (v,) for k, v in ALARMS.items()}), (("urgent",), {k: (v,) for k, v in URGENT.items()})):
    for _l, _v in _table.items(): SAY[_l].update(zip(_keys, _v, strict=True))
for _v in SAY.values(): _v["sos"] = re.findall(r"[^.।۔]*\b112\b[^.।۔]*[.।۔]", _v["safe"])[-1].strip()      # "If you are in danger now, call 112."

def _code(lang: str | None) -> str: return lang if lang in SAY else (lang or "en").split("-")[0] if (lang or "en").split("-")[0] in SAY else "en"
def say(key: str, lang: str | None, **words) -> str:
    """One of RAJI's fixed answers. All words go in at once, so a person's own "{when}" stays as they typed it; their full stop is not doubled."""
    def put(m):
        v = str(words.get(m[1], m[0])); return v + ("" if v[-1:] in tuple(".।۔!?…") else m[2])
    return re.sub(r"\{(\w+)\}([.।۔]?)", put, SAY[_code(lang)][key])

def when_words(due: int, now: int, lang: str | None = "en", trigger: str = "at") -> str:
    """ "tomorrow, 9:00 am", "every Monday, 6:30 pm", "28-12-2026, 9:00 am" in the person's language."""
    today, tomorrow, daily, every, names = DAY_WORDS[_code(lang)]; d, t = (dt.datetime.fromtimestamp(x / 1000, IST) for x in (due, now)); days = (d.date() - t.date()).days
    name = names.split()[d.weekday()]; hm = f"{d.hour % 12 or 12}:{d.minute:02d} {'am' if d.hour < 12 else 'pm'}"
    return f"{daily if trigger == 'daily' else every.replace('{d}', name) if trigger == 'weekly' else today if days == 0 else tomorrow if days == 1 else name + d.strftime(' %d-%m-%Y')}, {hm}"

@lru_cache(maxsize=1)
def languages() -> tuple[str, ...]: return tuple(SAY)
