"""What a person decided about each feature (R152 part A): its category, where it belongs, what it is for, what it overlaps with and
its risks. Everything that can be read from the code is read by gen_feature_inventory.py instead.

Category: A core social, B social extension, C optional extension, D kept but not available yet (WAITS says why)."""

# The 98 add-ons: key | category | place | overlaps with (keys or words) | risks.   S = only people's own lists and notes
ADDONS = """
glow.dailySpark|B|Communities|hush.nightQuestion (that one is between two friends)|public text
glow.capsules|B|Profile|glow.sunriseNotes (opens next morning)|private notes and media kept for long
glow.kudos|B|Profile|glow.complimentCards, glow.thankYouStories|unwanted contact
hush.pacts|C|Groups|hush.packingKits makes Pacts; hush.shopList|S
hush.tab|C|Groups|hush.sharedBudget, hush.expenseCards|amounts of money people owe; no money moves
hush.safeArrival|B|Messages|hush.silentCheck|safety: a missed alert matters; location is not collected
glow.vibeMeter|B|Feed|glowLikes, glow.reactions|S
musicSticker|Music sticker|Put one of our own sounds on a Blink, with small moving bars
wordCards|Word cards|Word cards that turn to another Indian language, added by the team
glow.streakGarden|C|Extensions|hush.chatStreak, hush.habitBuddies|may push people to come back daily
glow.microChallenges|B|Communities|glow.photoPrompt, glow.dailyDoodle, competitions|public posts
glow.spotlightWall|B|Explore|socOriginals (60-Second Fame)|chosen by staff
glow.hotTakeDuels|B|Communities|polls|public arguments
glow.gratitudeJar|B|Groups|hush.gratitudeRound (with the group)|private notes
glow.localPulse|B|Explore|places, glow.localDeals|rough area of a person
glow.skillSwap|C|Extensions|glow.tongueSwap, glow.mentorMatch; new SkillSwap module (R155) extends this one|meeting strangers
glow.askBox|B|Creator Studio|communityQuestions, glow.curiousCorner|unwanted questions
glow.memoryLane|B|Profile|recall, glow.throwbackThursday|S
glow.goalLadder|C|Extensions|glow.bucketBoard|public goals
glow.wishShelf|B|Profile|hush.giftPool, glow.moodboards|shows what a person wants
glow.photoPrompt|B|Communities|glow.microChallenges, glow.dailyDoodle|public pictures
glow.mentorMatch|C|Extensions|glow.skillSwap, glow.officeHours|adults meeting learners: 18+ only
glow.hiddenGems|B|Explore|glow.wanderLists, places|places named in public
glow.recipeBox|B|Collections|hush.recipeSwap (sends a recipe into a chat)|S
glow.bookNook|B|Explore|glow.playlistPins, hush.watchQueue|S
glow.meetupBoard|B|Communities|hush.planBoard, hoodPlus (Hood events)|meeting strangers in person
glow.collabCanvas|B|Creator Studio|collabRequests|shared media
glow.officeHours|B|Creator Studio|officialMeetings, glow.mentorMatch|booked time with strangers
glow.fanMissions|B|Creator Studio|glow.microChallenges|proof pictures
glow.moodboards|B|Collections|keepers (Saved), library|S
glow.timeLockPolls|B|Feed|polls, hush.deadlinePolls|S
glow.thankYouStories|B|Profile|glow.kudos, glow.complimentCards|names another person: shown only after they agree
hush.checkInCircle|B|Communities|hush.moodWeather|feelings: sensitive
hush.planBoard|B|Groups|hush.pollOfPlans, hush.tripPlanner, glow.meetupBoard|S
hush.birthdayBuddy|B|Messages|hush.groupAnniversary|date of birth: opt-in
hush.rideRota|C|Extensions|oneTapRide (a paid taxi, not this)|who travels with whom
hush.decisionDice|C|Groups|polls, hush.pollOfPlans|S
hush.giftPool|B|Groups|glow.wishShelf, hush.tab|amounts pledged; no money moves
hush.choreRotation|C|Extensions|hush.pacts|S
hush.watchQueue|B|Collections|hush.readLaterShelf, watchParty|S
hush.secretSanta|C|Extensions|hush.giftPool|S
hush.lendLog|C|Extensions|hush.tab|S
hush.habitBuddies|B|Communities|hush.workoutPair, hush.kindnessStreak|S
hush.tripPlanner|C|Groups|hush.planBoard, hush.packingKits|travel dates
hush.emergencyCard|B|Profile|emergency_info (one break-glass access for staff; this one is for chosen friends)|health data: very sensitive
hush.remindThem|B|Messages|sendLater|unwanted reminders
hush.meetingNotes|C|Extensions|hush.sharedNotesPad, officialMeetings|work notes
hush.memoryJar|B|Messages|savedHub (starred messages)|keeps copies of messages
hush.kindnessStreak|B|Messages|hush.chatStreak, hush.gratitudeRound|S
hush.quietReply|B|Messages|hush.nightOwl, wellbeing|shows when somebody is away
hush.confessionBox|B|Groups|socOriginals (Secret Cheer)|anonymous: bullying. Staff can see the sender
hush.timeZoneBoard|C|Extensions||rough location by time zone
hush.readLaterShelf|B|Collections|keepers (Saved), hush.watchQueue|links
hush.studySprint|C|Extensions|wellbeing|S
hush.sharedBudget|C|Extensions|hush.tab, hush.expenseCards|household money; no money moves
hush.voteToPin|B|Groups|polls|S
glow.sunriseNotes|B|Feed|glow.capsules, statuses|S
glow.remixRelay|B|Feed|blinkChains|public text by many people
glow.neighbourNod|C|Extensions|glow.localPulse|anonymous contact near a person's area: stalking
glow.creatorPollsBoard|B|Creator Studio|polls, communityQuestions|S
glow.complimentCards|B|Profile|glow.kudos, socOriginals (Secret Cheer)|unwanted contact
glow.eventCountdowns|B|Explore|hush.countdownTogether|S
glow.playlistPins|B|Collections|sounds|links to other sites
glow.twoTruths|B|Feed|chatGames|S
glow.bucketBoard|B|Profile|glow.goalLadder|S
glow.throwbackThursday|B|Feed|glow.memoryLane, recall|S
glow.vibeSwap|B|Communities|glow.shoutoutSwap|pairs strangers
glow.shoutoutSwap|B|Creator Studio|collabRequests|S
glow.fitCheck|B|Feed|glow.vibeMeter|ratings of a person's looks: bullying, adults only
glow.studyNotes|C|Extensions|learningCentre|copyright
glow.petCorner|B|Communities||S
glow.localDeals|B|Explore|oneTapDeals (offers shops publish themselves, off), businessBuzz|false offers
glow.dailyDoodle|B|Communities|glow.photoPrompt|public pictures
glow.creatorMilestones|B|Creator Studio|socOriginals (First 100 Club)|S
glow.curiousCorner|B|Communities|communityQuestions, questionPosts|wrong advice
glow.wanderLists|B|Explore|glow.hiddenGems|S
glow.tongueSwap|C|Extensions|glow.skillSwap|meeting strangers
glow.lendAHand|B|Communities|glow.meetupBoard|meeting strangers in person
hush.nightOwl|B|Messages|hush.quietReply, quietDays, wellbeing|a held message may be urgent
hush.groupRoles|B|Groups|hoodWatch (community moderators)|labels only, gives no rights
hush.shopList|C|Extensions|hush.pacts|S
hush.deadlinePolls|B|Groups|polls, glow.timeLockPolls|S
hush.voiceNoteNotes|B|Messages|voiceTranscripts (made by the server)|text of private speech
hush.chatStreak|B|Messages|hush.kindnessStreak, glow.streakGarden|may push people to write daily
hush.expenseCards|C|Extensions|hush.tab|UPI IDs: payment details
hush.houseRules|B|Groups|hoodWatch, hoodPlus (community rules)|S
hush.placeNoteDrop|B|Messages|orbit, location|says where a person is now
hush.countdownTogether|B|Messages|glow.eventCountdowns|S
hush.wakeUpBuddy|C|Extensions|hush.remindThem|when a person sleeps
hush.gratitudeRound|B|Groups|glow.gratitudeJar|S
hush.recipeSwap|B|Communities|glow.recipeBox|S
hush.workoutPair|C|Extensions|hush.habitBuddies|health data
hush.packingKits|C|Extensions|hush.pacts (it uses them)|S
hush.moodWeather|C|Extensions|hush.checkInCircle, statuses|feelings: sensitive
hush.nightQuestion|B|Messages|glow.dailySpark|S
hush.lostFound|B|Communities||contact with strangers
hush.silentCheck|B|Messages|hush.safeArrival|safety: alerts helpers
hush.sharedNotesPad|B|Groups|hush.meetingNotes|S
hush.groupAnniversary|B|Groups|hush.birthdayBuddy|S
hush.pollOfPlans|B|Groups|hush.planBoard, hush.deadlinePolls|S
"""

# Every other switch. [category | place] heads a group; then key | name | what it is for
REST = """
[B|Studio]
greenScreen|Green screen|Your own picture behind you in a video filmed in front of a plain green or blue background, made on our server
slowMagic|Slow Magic|Slow down or speed up one part of your own video, with an optional ease in and out
stitch|Stitch|Start your video with up to 5 seconds of someone else's public one, when they allow it
avatarMaker|Avatar maker|Draw your own avatar from parts; the picture is made on our server and stays yours
avatarPeople|3D people|Pick one of 24 ready 3D characters and a background colour as your photo (needs Avatar maker)
avatarMove|Moving 3D people|One of the 24 ready 3D characters stands, waves, walks or dances and speaks your words; drawn on the phone, words and voice stay there (needs 3D people)
faceLenses|Face tints|Drawn tints that follow your face on the front camera; the face is found on the phone only
faceLens_shades|Face tint: shades|Sunglasses on your eyes (needs Face tints)
faceLens_crown|Face tint: crown|A crown above your head (needs Face tints)
faceLens_catEars|Face tint: cat ears|Cat ears on your head (needs Face tints)
faceLens_bindi|Face tint: bindi|A bindi between your eyes (needs Face tints)
faceLens_moustache|Face tint: moustache|A moustache above your mouth (needs Face tints)
faceLens_halo|Face tint: halo|A halo over your head (needs Face tints)
faceLens_flowerCrown|Face tint: flower crown|A ring of flowers on your head (needs Face tints)
faceLens_stars|Face tint: stars|Little stars over your head (needs Face tints)
snapLooks|Zap looks|A Zap keeps its tint, words and town when it reaches the other person
[B|Explore]
spotlight|Stage|The most-watched short videos of the last days, never paid for
friendMap|Friend map|Friends who share their place with you, drawn around you by rough distance only
loopSeasonal|Festival Loop templates|A festival template for Loops while the team's festival theme is live
[B|Profile]
snapScore|Zap count|How many Zaps you sent and got; you choose who may see it
profileSong|Profile song|One of our own sounds on your profile
profileThemes|Profile looks|Colours and layout for your own profile
homeLayout|Home layout|Your own home page: feed, grid or Loops first
creatorPassport|Creator Passport|One page with a creator's own work, badges and links
whatNext|What next|The viewer picks what plays after a video
[B|Groups]
townIdentity|Hood identity|A Hood's logo and accent colour, set by its owner or admins
vibeForge|Create together|Invite people to edit one Drop with you; they say yes or no and can leave any time
[B|Messages]
chatMultiSelect|Pick several messages|Select many chats or messages at once to act on them
mentionJump|Jump to my mention|Go straight to where someone mentioned you in a chat
tonePreview|Tone preview|Hear a notification sound before you choose it
docPreview|File preview|A chat file says what it is before it opens
ghostMood|Ghost Mood|Post a Mood that only chosen friends see, for a short time
[A|Design]
vibeMarks|VibeMarks|One library of VibeLoop's own icons and emoji; the team publishes art for each mark (two people)
[C|Money]
creatorBooks|Creator books|A creator's own costs, supporters and profit estimate; no money moves
creatorSales|Creator sales|Shop links, thank-you names, sessions and shared sales for creators; no money moves
[B|Places]
travel|Places and travel|Places, trips and guides for travel in India, each part with its own switch
[A|Feed]
feedDial|Feed Dial|People tune their feed: friends or new people, calm or lively
feedPrefs|Feed preferences|People choose what their feed shows
notInterested|Not interested|Hide a post and see less like it
catchUp|All caught up|Says when there are no new posts left
relatedPosts|More like this|Similar posts under a post
ai_feed|Learned feed order|Orders the feed by what people really watch, with our own model
watchEvents|Watch time|Counts views and watch time
topicFollow|Follow a topic|Follow a hashtag, not only people
swipeWorlds|Swipe between Glow and Hush|Swipe to change section
dswitch|Glow and Hush switch|The button that changes section
hopBack|Hop back|Return to where you were in the other section
focusSwitch|Focus mode|Mutes the other section
glowLikes|Likes|Like a post
glow.reactions|Reactions|More ways to react than a like
glowComments|Comments|Comment on a post
glow.comments|Comments (planned name)|Planned master for comments
commentsV2|Edit and pin comments|Edit your comment; authors pin one
commentThreads|Comment threads|Replies can be folded
creatorHeart|Author's heart|The author marks a comment they liked
richReplies|Picture comments|Comment with a photo or a VibeMoji
mentionSuggest|Mention suggestions|Names appear while typing @
echoes|Echo|Ten-second voice reactions on posts
glowShares|Sharing|Share a post
post2chat|Share to a chat|Send a post into a chat
postInteractionControls|Likes and comments per post|Authors switch likes or comments off for one post
moodRing|Mood Ring|The current Mood colours the picture's ring
[A|Posts and video]
createHub|Create|One place to make a post, Blink, Flick or Loop
drafts|Drafts|Unfinished posts follow the person to another device
draftBridge|Drafts between sections|Carry a draft from Glow to Hush and back
audioPosts|Audio posts|Post a recording
canvasPosts|Canvas posts|Sound and words on top of a post
questionPosts|Question posts|Ask a question as a post
linkPosts|Link posts|Share a link as a post
linkPreviews|Link previews|A picture and title for a shared link
dualCamera|Two cameras|Front and back camera in one picture
sounds|Sound library|Sounds for posts
soundClips|Sound clips|Cut a song, or take the sound out of a video
darkroom|Darkroom|Crop, turn, draw and add stickers
liveCamera|Live lenses|Lenses drawn over the live camera
lookRecipes|Lens strength|Choose how strong a lens is
magicFilters|Magic filters|Looks our own server applies to a photo
moodPick|Look for the mood|Suggests a look by mood, time and weather
videoRender|Video processing|Cuts and prepares videos on our server
hlsRenditions|Smooth video|Video quality follows the connection
videoTimeline|Video timeline|Edit a video in steps
autoEdits|Suggested cuts|Suggests edits from the video itself
autoCaptions|Automatic captions|Captions made on our own server
captionExport|Save captions|Download a video's captions
cutroomMix|Music and voice-over|Mix music and a voice over a video
mediaViewer|Photo and video viewer|Swipe and zoom through a set
mediaHelpers|Best cover, clean sound|Picks a cover and reduces noise
mediaDownloads|Downloads|Save a post's media when its author allows it
glow.video.long|Long videos (planned)|Planned master for long videos
glow.video.short|Short videos (planned)|Planned master for short videos
glow.audio|Audio (planned)|Planned master for audio
glow.download|Downloads (planned)|Planned master for downloads
glow.embed|Embeds (planned)|Planned master for posts shown on other sites
glow.remix|Twists (planned)|Planned master for posts made from another post
duets|Side-by-side videos|Film next to somebody's public video
aiLabels|Made with AI label|Marks pictures and videos made with AI
imageAlt|Picture descriptions|People describe their pictures for screen readers
gifLibrary|GIFs|GIFs people uploaded and staff reviewed
stickerStudio|Own stickers|People make their own stickers
memeMaker|Meme Maker|Put words on a picture
posterMaker|Poster Maker|Make a poster in the app
studioFx|Studio effects|Video effects made on our server
studioJobs|Studio exports|Queue for big exports and conversions
[A|Blinks]
highlights|Blink archive and Glints|Keep old Blinks and show the best on the profile
blinkStickers|Blink stickers|Quiz, slider, question, countdown and link on a Blink
blinkChains|Blink Chains|Friends add frames to one group Blink
blinkChoose|Who sees a Blink|Choose the people for one Blink
blinkRichReplies|Rich Blink replies|Answer with a photo, file or voice
blinkShots|Screenshot notice|The author hears about a screenshot
storyViewers|Who watched|List of people who saw a Blink
[A|Loops]
loops|Loops|Series people watch together
loopExtras|Loop extras|Questions, notes and reports inside a Loop
loopBattles|Loop Battles|Two Loops compete for votes
[A|Profile]
followRequests|Follow requests|Private accounts approve followers
shareProfileCard|Profile card|Share a profile with a QR code
personas|Personas|Public, close-friends and work side of one profile
postArchive|Post archive|Hide own posts without deleting them
phoneColors|Own colours|Choose colours kept on this phone
amoledTheme|Black appearance|A fully black look that saves battery
voiceIntro|Voice intro|A short voice introduction on your profile
gameRounds|Game question rounds|At higher levels a game asks one short knowledge or logic question for a bonus
saathiClaude|Saathi with Claude|Saathi answers what the help pages do not, with Claude Haiku 5.5 (needs the AI plug on)
voiceCaption|Voice note on a photo|Add a voice note to your own photo post
loopWhy|Why this Loop scored low|Plain reasons for a low Loop Score, for its creator
talkCard|Say it instead|Speak a Mood and get the words back, with our own speech-to-text
vibeSync|VibeSync|People doing the same activity now, across sessions
reactionSelfie|Reaction Selfie|Answer a chat message with a selfie from the front camera; it is a photo reply the app shows round
moodBubble|Mood Bubble|Pick a mood in one chat and your own bubbles there take its colour for everyone in it, for a day
creatorCalendar|Creator Calendar|A month view above my scheduled Drops: how many go live each day; tap a day to see only those
hypeCircle|Hype Circle|A creator's new public Drops go by themselves, as a share card, into one group they own (adults only, no under-18 members, 5 a day)
loopCompare|Loop vs previous Loop|A Loop's score and reaction counts next to the owner's previous Loop, for the owner only
learningArchive|Learning Archive|A Loop archived under its release mark goes by itself into the owner's private creator memory with its plain reasons
reportDeepfake|Deepfake report reason|Speak Up and the chat report list offer "a made-up picture, video or voice of a real person"; urgent, resolved within 2 hours like morphed images
vibePulse|VibePulse|One page of your own week: time in the app, what you made and the replies it got, messages sent, pushes Focus held back; this week next to last week, only for you
installTrack|Install tracking|Counts installs and first use of promoted apps, once each, per product
certPinning|Certificate pinning|The app checks it talks to the real VibeLoop server, with a remote off switch
shareReceive|Share into VibeLoop|Share photos, videos, links and text from other apps
view360Sphere|360 sphere|Turn 360 photos as a real sphere on phones
dropAlerts|Drop alerts|Be told when a brand you chose launches a new drop
officialMeetings|Official meetings|Checked meetings with staff
pageFollow|Follow a page|Be told when a help or rules page you follow changes
quizTimer|Quiz timer|A countdown bar for each Team Quiz question
wanderVisited|Visited stops|Tick the Wander List stops you've been to, kept on the phone
loopStagePill|Loop stages|Shows whether a Loop is testing, released or archived
hubTabs|Help tabs|Glow and Hush tabs on the Help & Support page
motionPreview|Motion sample|A tile that plays a sample motion in the motion settings
settingsReset|Reset to defaults|Puts notifications, quiet hours and quality back to the defaults
permissionExplain|Permission notes|Says what the phone will ask for, before it asks
saathiSources|Helper sources|Shows the help articles behind a Saathi answer on request
saathiSuggest|Helper suggestions|Suggests a follow-up question under a Saathi answer
speakUpVoice|Speak Up by voice|Say a Speak Up report instead of typing it
fanTally|Reaction tally|After your own reaction, how a Loop version's reactions add up
trustScore|Own trust score|Your own score from account age, verification and standing, seen only by you
vibeMeter|Today's vibe|Your own activity today as a meter, seen only by you
viewerSwipeDown|Pull down to close|Pull a photo down to close the chat viewer
searchJump|Open at the message|Search opens the chat at the found message
draftLabel|Draft label|The chat list shows which chats have an unsent draft
extensions|Extensions|Where people switch extras on and off
appIcons|App icons|Choose the app's icon
tabEditor|Edit tabs|Move or hide the optional tabs
short_id|Short ID|A five-character public ID
short_id_search|Search by ID|Find a person by their ID
[A|Messages]
realtime|Live messages|Messages arrive at once
chatMedia|Photos and videos|Send photos and videos in chats
voiceNotes|Voice messages|Send a recording
voiceTranscripts|Voice as text|Read a voice message, made on our server
typing|Typing|Shows that somebody is writing
readReceipts|Read receipts|Shows that a message was read
sendLater|Send later|Choose when a message goes out
silentMessages|Silent message|Arrives without a sound
viewOnce|View once|A message that opens one time
snaps|Zaps|Photos that open one time
fadeChat|Disappearing messages|Messages that remove themselves
glowFadeChat|Disappearing messages (Glow)|The same for Glow messages
editHistory|Edited messages|Readers can see the earlier text
forwardLabel|Forwarded|Marks a message that was passed on
messageInfo|Message info|Who received and who read it
polls|Polls|Vote in a chat
chatCopy|Copy text|Copy a message
hushSettings|Hush settings|All chat settings in one place
smartFolders|Chat folders|Unread and muted chats in their own folders
unreadBrief|Catch up|Short list of unread messages, made on the phone
actionInbox|Asks of you|Messages that ask you for something, found on the phone
importantDigest|Important messages|A daily reminder about unread messages, made on the phone
savedHub|Starred messages|Starred messages beside saved posts
chatBubble|Chat bubble|A floating way into Hush
chatBackup|Chat backup|A locked file the person keeps
chatExport|Chat export|Save a chat as a file
calls|Calls|Voice and video calls
callsV2|Better calls|Reconnects by itself; speaker and earpiece
callLinks|Call links|A link that lets somebody call you
outbox|Offline outbox|Messages wait until there is a connection
hushToGlow|Post from a chat|Post your own photo from a chat to Glow
[A|Groups]
groupInvites|Group invites|Invite by link or QR code
groupCalls|Group calls|Call the whole group
groupCallRooms|Call rooms|Lobby, host controls and screen sharing
groupMediaLinks|Group files|Only current members can open the files
groupOwnerAccept|New group owner|A new owner has to accept
groupMessagePush|Group notifications|A notice for new group messages
roomTemplates|Room templates|Several rooms from one template
teamSpaces|Team groups|A group where only captains share files
groupPermissions|Group permissions|Who may post, add people and send view once
groupAddChoice|Who can add me to groups|People choose who adds them to groups
publicGroups|Public groups|Groups anybody can find and join
[A|Communities]
towns|Hoods|Communities around a subject
hoodPermissions|Local group permissions|Who may post and invite in a local group
hoodWatch|Hood moderation|Rules, join approval and bans
hoodPlus|Hood extras|Events, rules to accept again, reputation
regionalCommunities|Regional Hoods|A Hood can belong to a state or district
broadcastChannels|Channels|One person writes, many read
[A|Explore]
discover|Explore|Find new people and posts
searchV2|Search|Finds people in spite of typing errors
mineSearch|Search my things|Own notes, plans and saved posts in search
savedSearches|Saved searches|Keep a search
colourSearch|Search by colour|Find pictures by colour
moodSearch|Search by mood|Find posts by mood
ai_search|Learned search order|Orders results by what people open
ai_suggest|People you may know|Suggests friends of friends
contactMatch|Find by phone number|Only when both people agreed
[A|Notifications]
push|Notifications|Notices on the phone
noticeGrouping|Grouped notices|Similar notices become one
pushBundles|Bundled notices|Glow notices arrive together
pushCounts|Message count|A notice says how many messages wait
quietDays|Quiet hours per night|Each night can have its own times
quietHoldDeliver|After quiet hours|Held notices arrive as one summary
[A|Creator Studio]
creatorTools|Creator tools|Planner and tools without AI
insights|Insights|How posts are doing
creatorAnalytics|Creator numbers|Reach over time
audienceGrowth|Audience growth|Where followers come from
creatorGrowth|Growth hub|Learning and numbers for creators
collabRequests|Collab requests|Ask somebody to make a post together
[A|Business]
shoppingTags|Product tags|Tag your own products on a post
brandEnquiries|Work with me|Brands write to a creator
businessBuzz|Local Business Buzz|Checked businesses post news, offers and events
reviews|Reviews|Master switch for reviews
productReviews|Product reviews|Reviews of products people bought
vouches|Vouches|Reviews of creators
[A|Moods]
statuses|Moods|Short updates that end after 24 hours
moodMedia|Photo and video Moods|Moods with a photo or video
moodCircle|Who sees a Mood|Choose, hide and mute
[A|Settings]
settingsSearch|Search settings|Find a setting by typing
onboardingV2|Welcome steps|First steps for new people
navV2|New tabs|The other set of tabs
remarks|Remarks|Short notes from staff on a screen
languagePacks|Other languages|Translated app, after a native speaker checked it
rtlLayout|Right-to-left layout|For Urdu, Kashmiri and Sindhi
plainMode|Plain mode|A simpler look
focusRing|Focus ring|Shows where the keyboard is
hapticControls|Vibration|Light, strong or none
comfortSync|Accessibility on a new phone|The choices follow the person
prefsBackup|Settings backup|A locked file of the app's settings
vibeLite|Lite mode|Uses less data
demoMode|Demo without internet|The demo button on the sign-in page
showNotReady|Not ready notices|For testers only
blueprint|Screens from the server|Screens staff can change without an app update
[A|Safety and account]
e2ee|End-to-end encryption|Only the two people can read a chat
speakUp|Speak Up|Report something to staff
safeSearch|Safe search|Keeps adult results out
safetyWords|Word check|Marks public text for staff to look at
safetyRules|Safety rules|Rules that alert staff
ai_abuse|Hurtful comments|Folds a hurtful comment; the reader may open it
ai_signup|New account check|Lists suspicious new accounts for staff; blocks nobody
kindNudge|Are you sure?|Asks once before a hurtful comment
commentFilters|Comment filter|Holds comments of strangers and new accounts
commentRules|Comment rules|Who may mention me; slow mode
chatSafety|Chat safety panel|Block, report or leave from the chat
chatPrivacyMode|Chat privacy mode|Master switch for a chat's privacy options
screenProtection|Screen protection|Blocks screenshots where it is on
chatLock|Chat lock|A chat opens with the phone's lock
hiddenVault|Hidden Vault|Chats behind a PIN
vaultTap|Hide the vault|Three taps close the open vault
quietKeyboard|Quiet keyboard|No typing suggestions in the vault
duressPin|Decoy PIN|A second PIN that opens an empty vault
passwordChange|Change password|Change or reset the password
passkeys|Passkeys|Sign in without a password
wellbeing|Wellbeing|Daily limit, breaks and quiet time
copyrightFlow|Copyright reports|Report and answer a copyright claim
emailOldAddress|Old address notice|Tells the old address that the email was changed
piiEncrypted|Protected email and phone|Looks people up without reading the plain value
emergency_info|Emergency information|For an emergency; every look is recorded
qrTokens|QR invites|QR codes that end and have one purpose
transparencyReport|Transparency report|Public numbers for each half year
[A|Support]
supportRules|Support rules|Sorts new support tickets
liveSupport|Live support|Answers appear by themselves while support is there
ticketAutoCategory|Ticket subject|Suggests a subject for a ticket
chatbot|Help chat|Master switch for the help assistant
ai_saathi|Better help answers|Saathi finds the right help page more often
[A|Staff]
access_v2|Access layers|Who may use what, by person, plan and role
accessRequests|Access requests|Ask staff for a feature
staff_scopes|Staff limits|What each staff member may do
settingsHealth|Settings check|Shows settings that contradict each other
personBilling|A person's billing|One person's payments, for finance staff
holidayDates|Holiday dates|The list of Indian holidays staff keep
marketingPlans|Marketing plans|Plans and what was spent
[A|Public pages]
blog|The Loopdown and Hush Notes|The blog
news|Fresh Wire|News page
appLinks|Get the apps|The download page
promos|VibeLoop news cards|Cards about VibeLoop itself
publicSite.discover|Public Explore|Public posts on the website
publicSite.embed|Posts on other sites|Show a public post on another website
publicSite.player|Public player|Watch a public video without an account
publicSite.webApp|Web app|VibeLoop in the browser
[B|Explore]
places|Places|Search a place and show a small map
addonsHub|Extras pages|The pages that list the add-ons
socOriginals|Secret Cheer, First 100 Club, Color Day, 60-Second Fame|Four small social features behind one switch
brandDrops|Brand Drops|Posts by brands, on their own row
myAlgorithm|Your algorithm|People choose topics to see more or less of, and switch their own tuning on or off
timeBox|Time box|A short list that ends
discoveryReset|Start Explore again|Forget what Explore learned
moodDiscovery|Explore by mood|Posts that fit a mood
loopPulse|Loop Pulse|Topics people talk about now
dailyDigest|Daily digest|A short list for today
momentCards|Moment cards|Share a video from one point
focusViewing|Focus viewing|Hides side panels while watching
library|Library|History and saved posts
loopTrails|Loop Trails|Posts in an order, as a path
skillJourney|Skill Journey|Learn something in steps
communityPremiere|Community Premiere|Watch a new video together
competitions|Competitions|Contests with rules and winners
[B|Communities]
communityQuestions|Community Questions|Ask a community
creatorRequests|Creator Requests|Ask a creator for a video
hush.connect|Connect (planned)|Planned master for meeting people in Hush
hush.work|Work (planned)|Planned master for work chats
[B|Collections]
keepers|Keepers|The page of saved posts; Save Stack files them into stacks
[B|Profile]
recall|Recall|Own memories
lifeReel|LifeReel|Your VibeLoop story so far
myPlans|My plans|Own notes and plans
trust|Trust and Seals|Master switch for seals on profiles
sealsGlow|Seals in Glow|Shows seals in Glow
sealsHush|Seals in Hush|Shows seals in Hush
gamingPassport|Gaming Passport|Games won and badges
glow.passport|Passport (planned)|Planned master for the passport
proPassport|Professional Passport|Certificates and skills
[B|Messages]
emojiSections|Emoji sections|Groups in the reaction list
emojiSuggest|Emoji suggestions|While typing
mojiFavs|Favourite BubbleMojis|Kept on the phone
emojiKeyboard|Emoji keyboard|Type our own drawn emojis into chats, comments and posts; older apps see the normal emoji
landingHelpAsk|Help box on the website|Answers questions on the website from our published help articles only
landingContact|Website contact form|The contact page and its form; off: the page is gone and the site refuses messages (shows within a minute)
landingLogin|Website sign-in|Log in on the website; off: the page is gone and web sign-in is refused, the app is not affected (shows within a minute)
landingSignup|Website sign-up|Join on the website; off: the page is gone and web sign-up is refused, the app is not affected (shows within a minute)
landingTour|Website screen tour|The moving app screens on Home and Features (shows within a minute)
landingFaq|Website questions|The FAQ sections on Home, Features, audience pages and Help (shows within a minute)
landingOtherApps|Website other apps|The Nxa Ride cards on About and Products and the footer column (shows within a minute)
motionLibrary|Motion library|Ready-made movements to add to a video in Studio
partnerships|Business and creator partnerships|Businesses offer paid work to creators and agree terms inside VibeLoop
publicSite.views|Website view counts|Count how often a public Drop is opened on the website, shown to its creator
studioWrite|Writing help in Studio|A first caption, title, script or description written by our own text model
adworks.adLibraryPublic|Public Ad Library|Anyone can see which ads ran in the last 90 days and who paid for them
adworks.linkRecheck|Ad link re-check|Links in approved ads are checked again every hour; a bad one goes back to review
uploadHealthGate|Upload health check|A video is refused while the server can't process it, so nothing is kept half done
searchMoreTypes|Jobs and businesses in search|Glow search also finds open jobs and businesses with a live page
partnerHubRoles|More business team roles|Marketing manager and customer support roles in a business team
adPools|House and external ads|Our own products are advertised apart from businesses and are never charged
adZones|Ad zones|Places with their own advertising rules, switched on one by one by staff
adCoupons|Ad promo codes|Codes that give a business ad credit (ads only, never paid out), approved by two people, once per business
bizWebhooks|Business webhooks|Signed messages to a business's own server when a lead arrives (ids only), retried, with a delivery log
adGroups|Ad groups|Groups of ads inside a campaign; a group can only narrow who and where its ads show
smartChips|Reply suggestions|Short answers to tap
smartReplyChoice|Turn off suggestions|The person's own switch
slashCommands|Slash commands|Type / for a quick action
quickPolish|Quick Polish|Corrects grammar on the phone
phrasebook|Phrasebook|Ready phrases
hinglishTyping|Hinglish typing|Suggestions for Hindi in Latin letters
autoEditOneTap|Edit for me|One tap gives a posted video a plan of cuts and scene splits, with the splits moved onto the beat; nothing changes until the person keeps it
autoLook|Look suggestions|Suggests one or two of the app's own looks that suit a posted video's light and colour, and lets the author use one
autoQuotes|Quotes|Shows up to three lines from a posted video's own captions, spoken in its liveliest parts, for the author to copy
autoTeaser|Teaser|Joins up to three of a posted video's liveliest parts into one short video the author can post as a new Drop
autoHighlights|Highlights|Shows how lively each second of a posted video is, numbered parts for a long video and up to three short clips worth sharing, found from the picture and sound only
drawLayers|Draw on photos|Pen, marker, highlighter, line, arrow, circle and rectangle drawn on a picture, kept as vector strokes and burned into the saved photo or video (needs exportLayers)
indicTyping|Typing help in seven scripts|Suggestions for Bengali, Gujarati, Gurmukhi, Odia, Telugu, Kannada or Malayalam typed in Latin letters, made on the phone
dualFrame|Dual Frame|Two chosen photos posted as one picture, side by side or one above the other
gameMatch|Find a player|Find someone to play a chat game with, and start a game from a chat
tanglishTyping|Tanglish typing|Suggestions for Tamil typed in Latin letters, made on the phone
typingThemes|Typing area themes|Colours and backgrounds for the box where people type a message
autoDub|Dubbing|A posted video's speech in another Indian language, made by the app's own models, for the author to check before using it
watchParty|Watch together|Watch a Flick at the same time
chatGames|Games|Master switch for the games in chats
gameRewards|Game rewards|Master switch for rewards
rewardBadge|Badge rewards|Win a badge
rewardSkin|Skin rewards|Win a look for a game
[C|Extensions]
levelUp|Level Up|Optional help and first steps
learningCentre|Learning Centre|Short lessons
learnReadNext|Read next|Suggests the next lesson
algorithmGuide|How the feed works|Explains it simply
captionGuide|Caption guide|How to write a caption
videoGuide|Video guide|How to make a video
smartFilters|Smart Filters|Master switch for words, time and place on a photo
sfSmartText|Smart text|Words that fit the photo
sfAnimatedText|Moving text|Text that moves
sfCustomTemplates|Own templates|Save an overlay
sfDate|Date|Date on a photo
sfTime|Time|Time on a photo
sfAutoTime|Automatic time|Fills in the time
sfFestival|Festival|Festival overlays
sfMood|Mood|Mood overlays
sfMultilingual|Other languages|Overlays in other languages
sfLocation|Place|A place the person types
sfAutoLocation|Automatic place|Fills in the place
sfWeather|Weather|Weather overlay
sfWeatherInfo|Weather details|More about the weather
speechInput|Voice typing|Speak instead of typing, on our own server
speechOutput|Read aloud|Reads text aloud, on our own server
translation|Translation|Translates on our own server
saathiVoice|Saathi's voice|Talk to the help assistant
assessments|Skill tests|Tests with a certificate
credits|Points|Points, never money
worthit|WorthIt|A product somebody named on a post
worthitBest|WorthIt best list|The best rated
worthitReviews|WorthIt reviews|Reviews of it
[D|Explore]
trendcheck|What's In|A list of which features are ready: for staff
live|Live Lane|Find live sessions and be reminded
scheduledLive|Scheduled live|Announce a live session
location|Location|Master switch for location
nearby|Nearby|People and posts near you
orbit|Orbit Map|Friends share where they are
orbitPrecise|Precise Orbit|The exact place instead of a rough one
locationDiscovery|Location in the feed|Uses the area to order posts
location_consent|Place at sign-in|Asks for the place, by choice
location_precise|Exact place|Keeps the exact point, by choice
jobs|Jobs|Job offers and applications
internships|Internships|Internship programme
professionPlans|Plans by profession|Plans for one profession
areaPlans|Plans by area|A plan for one state or zone
catalog|Feature list|The page that lists features
[D|OneTap]
oneTap|OneTap|Master switch for ordering in one place
oneTapFood|OneTap Food|Order food
oneTapRide|OneTap Rides|Book a ride
oneTapParcel|OneTap Parcel|Ask a LoopVib business in a town to take a parcel
oneTapGrocery|OneTap Grocery|Send a grocery list to a LoopVib shop in a town
oneTapFlights|OneTap Flights|Ask a LoopVib business in a town to arrange a flight; nothing is booked or paid
oneTapHotels|OneTap Hotels|Ask a LoopVib business in a town about a room; nothing is booked or paid
oneTapGifts|OneTap Gifts|Ask a LoopVib shop in a town for a gift
oneTapDeals|OneTap Deals|Offers that LoopVib businesses published themselves, and a question about one
oneTapOrders|OneTap Orders|The person's orders in one list
priceCompare|Compare prices|The same thing at several partners
partnerReviews|Partner reviews|Reviews of OneTap partners
worthitShops|WorthIt shops|Where a product is sold
[D|Money]
money|Money|Master switch for every payment
tips|Props|Tips for creators
subscriptions|Backstage Pass|Paid plans
store|Stash|A creator's shop
paidLoops|Paid Loops|Loops people pay for
payouts|Payouts|Money to creators
platformFees|Platform fee|VibeLoop's share of an order
creatorFees|Creator fees|What VibeLoop keeps of each sale
earn|Earn|Memberships and creator income
chosenPosts|Drops for chosen people|Share a Drop with only some people, or everyone except some
chosenFlicks|Videos for chosen people|Share a video with only some people, or everyone except some
chosenPickNumber|Pick people by phone number|Choose who sees a post by typing a phone number
membersPosts|Members' posts|Posts only members see
wallet|Wallet credits|Credits to spend, not cash
billPreview|Cost preview|What a saved campaign can cost
rewardCash|Cash rewards|Win money
rewardCoupon|Coupon rewards|Win a coupon
rewardGift|Gift rewards|Win a gift
winnerDetails|Winner details|What a winner must give to receive a prize
[D|Ads]
ads|Boosts|Posts shown more for money
adsEasy|Easy ad|One short form for small shops: a line, a photo, a place, a budget; it becomes an ordinary draft
adsHold|Hold and run again|A business puts its own ad on hold, also until a time, and runs it again
adsSlots|Ad times|A business chooses the times of day and the days its ad is shown
adsSlotPrices|Price by time of day|The admin sets a higher or lower ad price for each time slot
adsAge|Ad age choice|A business chooses the ages its ad is for, never under 18
adsGender|Ads for women or men|A business chooses women or men, matched only to people who told us for ads
adsDevice|Ad device choice|A business chooses phone, tablet, computer, Android, iPhone or the website
adsReadLang|Languages people read|A person says which languages they read, and ads in those languages can reach them
adsSmallZones|Small ad areas|A business draws up to five small areas on the map for its ad
adsRajiFill|RAJI fills the ad form|A business says what it sells and RAJI fills the easy ad form for it to check
adsBudgetChange|Campaign budget change|Owners change a running campaign budget; only the owner raises; a large raise needs a second person
adsManagerApp|Ads Manager app|The separate Ads Manager app for advertisers (web and mobile), shown only while adsManager is on
learnRoute|Learn Route|The Learn Route module: learning discovery and direct navigation (master switch)
learnRouteMobile|Learn Route in the app|Learn Route visible in the VibeLoop mobile app
learnRouteWeb|Learn Route on the website|Learn Route on the main VibeLoop website
learnRouteLanding|Learn Route on the landing page|Learn Route sections on the public landing page
learnRouteAdsWeb|Learn Route Ads in the Ads website|Learn Route Ads in the Ads Manager website
learnRouteAdsMobile|Learn Route Ads in the Ads app|Learn Route Ads inside the mobile Ads Manager
learnRouteSearch|Learn Route search|Search and category filters for Learn Route
learnRoutePhysical|Physical learning places|Verified physical institutions and centres
learnRouteOnline|Online learning resources|Verified online courses and learning platforms
learnRouteNavigate|Learn Route navigation|Open a verified destination in a maps app or a verified course link
learnRouteMap|Learn Route map|Map view of verified learning destinations
learnRoutePlanner|Learn Route planner|Multi-stop learning route planner
learnRouteSaved|Saved learning places|Save favourites and recently viewed learning places
learnRouteFree|Free learning listings|Free learning listings
learnRoutePaid|Paid learning listings|Paid learning listings, clearly labelled
learnRouteFeatured|Featured learning|Featured learning opportunities
learnRouteHush|Learn Route in Hush|Learn Route integration in Hush
learnRouteGlow|Learn Route in Glow|Learn Route integration in Glow
learnRouteNotify|Learn Route notifications|Learning notifications
learnRouteAds|Learn Route advertisements|Learning-related advertisements
adsManager|Ads Manager|Master switch for advertisers
trustAutoDecide|Automatic proof check|A genuine proof is accepted by itself; a wrong number is asked again
invoiceRegister|Invoice register|One list of every invoice and receipt for finance, with CSV export
invoiceNotice|Receipt notice|An in-app notice when a payment's receipt is ready
shopShipping|Shop delivery|Physical goods from a chat order: address, shipped with tracking, received; shop needs a verified PAN/GSTIN
earlyAccess|Creator early access|Fans pay the admin-set price to see a creator's Drop before everyone else
adsPerson|Ads for this person|Staff can switch advertising off for one person, a region or a role
taxRules|Tax rules|TDS/TCS rates, SAC per category and promo credit booking, set by finance
campaignMirror|Campaign Mirror|A campaign placed on the web also shows on the public website
adsMoreBids|More ways to pay for ads|Advertisers can pay per action, per engagement, a flat price per day or for the whole run
forgotPassword|Forgot password|People reset a forgotten password with a code sent to their email or phone
leadChat|Chat with leads|Open a chat with a lead who agreed to be contacted, and a Hush group per lead form
invoicePdf|Invoice PDF|Download a receipt or tax invoice as an A4 PDF
adsPrepayFull|Pay before the ad starts|A campaign starts only when the ad wallet covers its whole budget
adworks.ctaByGoal|Buttons by goal|An ad's button must fit its campaign goal
rootedWarning|Rooted phone warning|A warning in Login & security when the phone looks rooted or jailbroken
adworks.qrConnect|Campaign QR codes|A QR code for an approved ad that opens its own website, app, group or lead form
experimentLog|Experiment log|A permanent staff record of experiments and what was learnt
adsManagerApp|Ads Manager in the app|The Ads Manager section inside the main app, for advertisers (R180)
adsDelivery|Ad delivery|Why an ad did or did not show
adsOutcomeBilling|Pay per result|Pay for a lead, install or download
adsGuide|Ads guide|Lessons for advertisers
adNumbersFloor|Small numbers hidden|Hides exact numbers of very small campaigns
boostSeen|Charged when seen|A boost costs only when it was seen
leadForms|Lead forms|Forms in an ad
leadFormReview|Form check|Staff approve a form first
leadFormWords|Form word rules|A form may not ask for Aadhaar, bank details or health
adworks.ai|Ad suggestions|Suggestions for a campaign
adworks.learn|Ads lessons|Lessons inside Ads Manager
adworks.looks|Ad looks|Ready looks for ads
adworks.autosave|Autosave|Saves a campaign while it is made
adworks.measure|Ad results|How an ad did
adworks.compose|Post to Glow page|A business posts to Glow from the Ads Manager
adworks.audiences|Saved audiences|Targeting choices a business saves and reuses
adworks.installs|App installs page|Install campaigns and their verified installs
adworks.creativeLibrary|Creative library|All of a business's ads in one place
adworks.team|Team page|People who work on a business account
adworks.leadsInbox|Leads inbox|The leads a business's ads brought in
adworks.placeRadius|Place and radius targeting|Ads aimed at a point and a distance; the km range stays in the ads policy
adworks.hushLanding|Hush business page|The page about Hush for businesses (no ads)
adworks.planner|Campaign planner|A month calendar of the business's own campaigns in India time; it only reads, dates change in the campaign form
adworks.brandSwitch|Brand switch|Work on one of the business's brands at a time: the campaign list shows that brand, a new campaign starts with it
adworks.abTests|Compare two ads|Shows which of two works better
adworks.adLibrary|Ad library|Public list of ads
adworks.audienceReport|Audience report|Who saw an ad, in groups
adworks.advertiserType|Advertiser type|Person, business or agency
adworks.appeals|Ad appeals|Ask for a second look
adworks.teamRoles|Team roles|Who may do what in an ad account
adworks.testEvents|Test events|Check that results arrive
adworks.studioCreatives|Studio ads|Ads made in Studio
adworks.trustcheck|Trustcheck for advertisers|Checks an advertiser's documents
adworks.trustedSeal|Trusted advertiser seal|Shown after the check
[D|Profile]
trustcheck|Trustcheck|Checks a business or person before a seal
trustVault|Trust documents|Where the documents are kept, locked
realmark|RealMark|Mark for real pictures
[D|Safety and account]
sealed|Sealed messages|New encryption for chats
sealedGroups|Sealed groups|The same for groups
audioSlides|Sound in a photo post|One recording added among the photos and videos of a post; needs Audio posts
callHold|Hold a call|Put a one-to-one call on hold and pick it up again; letting go of a hold always works
feedLanguages|Feed languages|Each person picks the languages they read, and the feed prefers posts in those
moodCity|City on Moods|Show your profile city on a Mood; each person also turns it on for themselves
safetyNumbers|Safety numbers|Compare a number or scan a QR with a friend to check that a chat's encryption keys are really theirs
zapTools|Zap camera tools|Gallery, zoom and flash in the Zap camera (the app only)
webKeyWrap|Locked chat key in the browser|The web app keeps its end-to-end encryption key locked by a browser key that can't be copied out, instead of as plain text
legalHold|Legal hold|The owner can stop one account from being erased (a court or police order); the person is not told why
sealedCache|Sealed chat cache|The offline copy of chats on the phone is encrypted with a key kept in the phone's keychain, and the key is deleted at sign-out
callRelay|Private call route|Calls go only through the relay, so the other person never sees your network address
callScreenShare|Share screen in calls|Show your screen to the other person during a video call
resumeScreen|Pick up where you left|The app opens on the screen you were on before it closed
viewOnceMark|Name on view-once|The viewer's own name is drawn across a view-once photo or video, so a copy says who took it
safetySignals|Safety signals|Tells staff when an adult writes first to many under-18s, or when new accounts send a wave of reports; names nobody
supportReportFile|Support report file|Staff can save a support report as one file for a case
starUnstar|Unstar in Star Box|Take a message out of the Star Box from the list itself
callMissedLabel|Missed call label|A MISSED label on missed incoming calls in the Ring Log
callLogSwipe|Swipe to call back|Swipe a Ring Log row left to call back; a tap still calls
chatDateChips|Date chips in chats|Today, Yesterday or the date between the days of a chat
chatUnreadDivider|Unread line|An "Unread messages" line where the new messages start, set when the chat opens
callControlsAutoHide|Hide call buttons|In a video call the buttons hide after 4 seconds and come back on a tap; never with a screen reader, never on the web
callSwipeAnswer|Slide to answer|Slide to answer a call instead of the Answer button; a tap or a screen reader still answers
expenseSettled|Settled mark|Anyone in the chat can mark a shared payee card settled, or take it back; everyone sees who and when; no money moves
meetingPages|Meeting pages|Set up meetings and interviews in the app, with a page for each meeting
adCallButton|Call button on ads|A "Call now" button on an ad that dials the business's own profile number
vibeSphere|VibeSphere|One page with what is happening around the person now: friends sharing their place, their Hoods, places with live Blinks; counts only
vibeQuest|VibeQuest|Missions in the real world; a step can be checking in at a place by its name, never coordinates, never for under-18s
vibeBridge|VibeBridge|One place for opportunities: open jobs, shifts, skill swaps, collaboration requests waiting, and new leads for a business
priceCheck|Price check for sellers|When a seller sets a price far off what similar items cost here (a zero too many, paise for rupees), they are asked to look again; nothing is refused or changed
jobApplicationsExpire|Old job applications go|Applications to a job that closed long ago are deleted with the retention run, unless a complaint about it is open
ai_spam|Spam check on comments|Our own small model holds a likely spam or scam comment on a public post for the author to review; nothing is deleted, Hush is never read
suspendDays|Suspensions that end|Staff can suspend an account for 7 or 30 days, and it ends by itself instead of lasting until somebody lifts it
vibeSafe|VibeSafe|A help page about scams: common tricks, how to spot them and how to report one
ai_fraud|Likely fraud first|Staff see the fraud flags most likely to be real at the top of the queue; off means newest first
storeRevoke|Take back a store file|Finance staff can withdraw a store file someone bought, and give it back, with the reason recorded
adminPostDesk|Admin post desk|Staff can browse recent Glow posts and take one down, the same way a report does; the author is told
callRelay|Private call route|Calls go only through the relay, so the other person never sees your network address
callScreenShare|Share screen in calls|Show your screen to the other person during a video call
resumeScreen|Pick up where you left|The app opens on the screen you were on before it closed
viewOnceMark|Name on view-once|The viewer's own name is drawn across a view-once photo or video, so a copy says who took it
safetySignals|Safety signals|Tells staff when an adult writes first to many under-18s, or when new accounts send a wave of reports; names nobody
supportReportFile|Support report file|Staff can save a support report as one file for a case
starUnstar|Unstar in Star Box|Take a message out of the Star Box from the list itself
callMissedLabel|Missed call label|A MISSED label on missed incoming calls in the Ring Log
callLogSwipe|Swipe to call back|Swipe a Ring Log row left to call back; a tap still calls
chatDateChips|Date chips in chats|Today, Yesterday or the date between the days of a chat
chatUnreadDivider|Unread line|An "Unread messages" line where the new messages start, set when the chat opens
callControlsAutoHide|Hide call buttons|In a video call the buttons hide after 4 seconds and come back on a tap; never with a screen reader, never on the web
callSwipeAnswer|Slide to answer|Slide to answer a call instead of the Answer button; a tap or a screen reader still answers
expenseSettled|Settled mark|Anyone in the chat can mark a shared payee card settled, or take it back; everyone sees who and when; no money moves
worldWindow|World Window|Discover shows what people in another state the person picks are watching (public Drops, counted without names)
placeBlinks|Blinks from a place|Tap a Blink's place to see the live Blinks for everyone tagged with it; never under-18s, never coordinates
adEnquiries|Ads that ask for messages|A business can run an ad whose goal is messages or a form from interested people
adArea|Where an ad runs|A business picks the area its ad runs in; a person's rough place (about 1 km) is used only if they already allowed location elsewhere, and never in Hush
businessPage|Business page|A business gets its own page with an editor and a card customers see; without GST, Udyam, CIN or FSSAI it says "not verified"
businessPlans|Business plans|Staff can mark ordinary plans as business plans, giving more people in the workspace and more updates a day
phoneAccounts|Several accounts on one number|Up to 5 accounts can share one mobile number, and sign-in asks which account to open
gameHistory|My match history|Each player sees their own past chat game matches; nobody else sees it and it doesn't name the other players
gameSkill|Fair matches|Find a player pairs people who play about as well as each other
exploreCaptions|Captions on Explore|A caption under each Explore tile; long ones fade out with "more"
exploreCollabAvatars|Both faces on collabs|Explore tiles for a collab Drop show both people's pictures
explorePeek|Peek in Explore|Long-press an Explore tile for a bigger look without leaving the grid
exploreAltText|Picture description in Peek|The Peek shows the picture's description
exploreReactions|Reactions in Peek|React to a Drop from the Peek
exploreSaveToCollection|Save from Peek|Save a Drop to a Save Stack from the Peek
exploreTranslate|Translate in Peek|Translate a Drop's words from the Peek (also needs translation)
exploreOwnStats|Own reach in Peek|On your own Drop, the Peek shows its reach since it was published
exploreSuggestions|People to follow in Explore|Suggested people to follow; "Not now" hides one on this phone and Shuffle reorders them
flicksSeekTap|Double-tap to skip|Double-tap the left or right side of a Flick to go back or forward 5 seconds
flicksSpeedChip|Flick speed|Play a Flick at 0.5x, 1x, 1.5x or 2x, for this viewer only
flicksBuffering|Loading ring|A soft ring while a Flick waits for data
flicksWatchAgain|Watch again|A Flick stops at its end with "Watch again" instead of looping
flicksSwipeHint|Swipe hint|The first time someone opens Flicks, "Swipe up for more" shows until they swipe once
flicksSoundPage|Sound page from Flicks|Tap a Flick's sound to see the sound and the other Drops that use it
productWishlist|Product heart|A heart on a product, kept only on this phone; nobody else sees it
productZoom|Product zoom|Tap a product picture to see it full screen with pinch zoom
audioWaveform|Recording waveform|The mic level while recording is drawn as a waveform that stays with the take
searchRecentRemove|Remove one recent search|Remove a single recent search instead of only Clear all
noticeDayHeaders|Notice day headers|Today, This week and Earlier above the notices
profileCoverParallax|Moving cover|The profile cover moves at half speed as the page scrolls
highlightsViewer|Watch highlights|Tap a highlight cover to watch its Blinks full screen, one after another
blinkArchiveMonths|Months in Blink archive|Month headers in the Blink archive instead of one flat grid
blogReadProgress|Reading line|A thin line at the top of a blog or news page shows how far you have read
earnDonut|Earnings ring|The "By stream" earnings shown as a ring, each stream's share of the total
earnPayoutCountdown|Next payout countdown|Shows when the next pending earnings become available and how much
insightsReachBars|Reach bars|Each top post's reach (or views) shown as a bar in Insights
growthStreak|Posting streak|Shows how many days in a row you have posted a Drop
lensTapFocus|Tap to focus|Tap the camera picture to focus there; a square shows where
lensGrid|Camera grid|Thirds lines on the camera to line up a shot
liveSignalBars|Live signal bars|The host sees their connection strength when it is weak
liveNewFollowers|New followers in live|The host sees how many people followed them since the live began; a count only, no names
flopLessonFlip|Flip to the lesson|A Flop card shows the experiment; a tap turns it to the lesson and back
editorTimelinePinch|Pinch the timeline|Two fingers on the editor timeline zoom it in and out
editorClipDrag|Drag clips|Drag a clip along its track; it snaps to the start, the playhead and other clips' edges
photoTags|Photo tags|Tag people on a photo; the tagged person must approve before anyone else sees it and can remove it any time
reposts|Reposts|Repost a Drop only when its author allows it, always pointing to the original
duckCurve|Music under voice|Choose how far the music goes down under your voice when a video is rendered (needs videoTimeline)
productVariants|Product colours|A seller adds colour versions of a product, shown as swatches with their own picture
moodGlow|Moods in Glow|A person's Mood can show in Glow too, if they also turn it on; never for private, restricted or under-18 accounts
blinkLimits|Blink open limits|A Blink's photo or video can be opened only 1, 3 or 5 times and shown for 1 to 10 seconds; it does not stop screenshots
finishMyLine|Finish My Line|A chat game where up to 12 people each add a part to finish a sentence (also needs chatGames)
cutroomLooks|Join clips looks|Transitions between clips (fade, black, slide, wipe) and a square or wide video shape in Join clips
[C|Groups]
groupThreads|Threads|Replies to a group message gather under it instead of filling the chat
groupTopics|Topics|A group's admins name topics; each message can belong to one
groupRoles|Roles|A group's admins make roles that allow or take away posting, links, media, pinning or muting
groupAutomod|Automatic moderation|A group can refuse links or hold them for review, and limit messages a minute per member
groupBots|Bots|Bots made by members post in groups that add them, through VibeLoop's own API only
voiceRooms|Voice room|A group's audio room that stays open, rings nobody, and people drop in
groupStage|Stage|On a group call only the speakers the host chose can talk; the rest listen
groupBoost|Community boost|Members whose plan includes it boost a group to unlock more topics and roles
groupNicknames|Nicknames|A member's name in one group, seen only by that group
membersTable|Members table|Reads who is in a chat from a table built for very large groups
[C|Loop modules]
loopServices|Loop Services|Ask for a service on the public board; verified professionals answer with a price
queueLive|QueueLive|A verified shop or clinic opens a waiting line; people take a number and see how many are ahead
splitNow|SplitNow|Whoever paid a shared expense reminds the people who still owe, once a day
findBack|FindBack|A lost and found board; contact happens in a chat, never through numbers in the post
liveCart|LiveCart|A seller runs a live video session showing their store's products
safeCircle|SafeCircle|A quiet alert to a few chosen helpers; not an emergency service
approveFlow|ApproveFlow|Ask up to 5 people in a chat to approve something in turn
shiftConnect|ShiftConnect|Shifts offered by verified organisations; workers can ask to swap
reuseLoop|ReuseLoop|Give away things or ask for them on a public board
learnLive|LearnLive|Live classes as video sessions with quick quizzes; not recorded
volunteerNow|VolunteerNow|Volunteering with verified organisations, who mark who came
[C|Platform]
liveReactionCounts|Live reaction counter|A post's author sees reaction counts change live
deviceRateLimit|Per-phone limit|Writes are also counted per phone, to slow many accounts on one phone
feedWindow|Feed window|For You and Trending rank only the newest posts, for very many users
unifiedSearch|One search|One search over people, posts, places, food, jobs, businesses and more
audienceHours|Active hours|A creator sees at which hours their audience reacts, counts only
vibeRooms|VibeRooms|Room themes the admin keeps; a group's admins apply one in one step
feedStats|Feed numbers|Staff see how the feed is used: impressions and sources, rounded and never per person
searchTop|Popular searches|Staff see the most searched words, only words many different people searched
[C|Admin and settings, vibeloop5]
adCards|Carousel and event ads|Ads with several cards or an event date, shown in the app when ads are on
adLeadForm|Lead-form ads|An ad that opens a short form so a business can ask to be contacted
callFilters|Call filters|Choose who may call: everyone, people you know, or nobody new
coupons|Plan coupons|Codes that lower the price of a plan, set by staff
fontChoice|Font choice|Each person picks the letter style the app uses for them
ghostSchedule|Ghost schedule|Set times when one appears offline in Hush
homeDistrict|Home district|A person's own district, used for local things they choose
moneyReminders|Money reminders|Tell people before a price quote ends or when a campaign has used most of its budget
notifTypes|Notification types|Turn single kinds of notifications on or off, one by one
supportProblems|Support patterns|Problems that keep coming to support become a help article or a staff task
vibemojiPictures|VibeMoji pictures|Our own drawn emoji pictures in pickers
videoControls|Video controls|Playback speed, skip and captions on videos
watchHistory|Watch history|The Drops one watched, kept for the person and clearable by them
enterprise|LoopVib for Enterprise|Master switch for the company panel: one company with its brands, branches, people, campaigns and bills. Each company also has its own switches
entBulkSetup|Enterprise bulk setup|Add branches from a CSV file, checked row by row, with undo for 24 hours
entCampaigns|Enterprise campaigns|One campaign for a whole company, chosen brands, branches or zones
entBudgets|Enterprise budgets|Total, daily and monthly limits by company, brand, branch and zone that stop at the limit
entPayments|Enterprise bulk payments|One test-mode payment and one invoice split by brand
entDeals|Enterprise bulk deals|One deal across many branches with dates and a spending limit
entSlabs|Enterprise slabs and prices|Prices by company, brand, module, zone and date, each on or off
entBranchMap|Enterprise branch map|A company's branches on Vibe Map
entRji|Enterprise RJI help|RJI answers a company from its help pages and what the person may see
entRequestForm|Enterprise request form|A business asks for a company panel; staff approve each one
entHelp|Enterprise help pages|Step-by-step pages for companies
entSso|Enterprise company sign-in|Company sign-in on the Ads website with OpenID Connect, approved by staff
businessAppeals|Business appeals|A business whose account staff refused can appeal once; staff decide in the one Appeals desk and a reversal only sends it back to review
featureRulesBusiness|Rules by business|Feature Centre rules can include or leave out businesses by their category or by the business itself
postVersions|Media versions after posting|Replacing a posted Drop's media keeps its id, likes and comments; the old media is kept as a version the author can see
draftsRecovery|Draft recovery|The composer keeps a copy on the phone (a week at most) and offers Continue where you left off; posting or Start fresh removes it
"""

# Category D: why people can't have it yet (first match wins: key, then place)
WAITS = {
    "trendcheck": "A list of development work: staff only",
    "catalog": "It lists features, including unfinished ones: staff only until it is the Extensions page",
    "live": "Real broadcasting needs a live video server and tests on phones; until then only discovery and reminders",
    "scheduledLive": "Waits for real broadcasting",
    "jobs": "Paid posting needs a payment provider and a legal check", "internships": "Waits for partner companies and a legal check",
    "professionPlans": "Paid plans need a payment provider", "areaPlans": "Paid plans need a payment provider",
    "worthitShops": "Needs agreements with shops",
    "trustcheck": "Staff must be able to check documents first (review team and provider)", "trustVault": "Waits for Trustcheck", "realmark": "Waits for Trustcheck",
    "sealed": "Waits for a security review and tests on phones", "sealedGroups": "Waits for the legal sign-off and tests on phones",
    "Explore": "Location is for admins only, by the owner's decision", "OneTap": "Needs real providers, their APIs and signed agreements",
    "Money": "No payments in the first release: needs a payment provider and the owner's approval", "Ads": "No ads in the first release: needs payments and the owner's approval",
}

# Reserved names: no code behind them yet (checked by hand; the script drops out of this list anything the code starts to read)
NAMES_ONLY = {"glow.passport", "hush.connect", "glow.video.long", "glow.video.short", "glow.audio", "glow.download", "hush.work", "glow.comments", "glow.reactions", "glow.embed", "glow.remix"}

# Needs something from outside VibeLoop
EXTERNAL = {"push": "Expo push, Apple and Google", "calls": "A TURN server for some networks", "callsV2": "A TURN server for some networks", "groupCalls": "A TURN server",
            "groupCallRooms": "A call server (SFU)", "live": "A live video server", "emailOldAddress": "A mail server", "passkeys": "The domain's passkey settings", "appIcons": "A new store build",
            "autoCaptions": "whisper.cpp on our server", "speechInput": "whisper.cpp on our server", "voiceTranscripts": "whisper.cpp on our server",
            "speechOutput": "A free voice model on our server", "translation": "A free translation model on our server", "places": "Map data", "sfWeather": "Weather data", "sfWeatherInfo": "Weather data",
            "videoRender": "FFmpeg on our server", "hlsRenditions": "FFmpeg on our server", "studioJobs": "FFmpeg on our server", "magicFilters": "FFmpeg on our server", "mediaHelpers": "FFmpeg on our server",
            "cutroomMix": "FFmpeg on our server", "studioFx": "FFmpeg on our server", "autoEdits": "FFmpeg on our server"}

OVERLAPS = {"keepers": "Save Stack (same saved posts, filed in stacks): one Collections page, two entrances", "library": "keepers", "savedHub": "keepers",
            "levelUp": "learningCentre", "trendcheck": "catalog", "adworks.trustcheck": "trustcheck", "glow.comments": "glowComments", "glow.reactions": "glowLikes",
            "glow.remix": "duets", "glow.download": "mediaDownloads", "glow.embed": "publicSite.embed", "glow.audio": "audioPosts", "glow.passport": "gamingPassport",
            "worthit": "productReviews", "emergency_info": "addons.hush.emergencyCard", "wallet": "credits (points, never money)", "nearby": "orbit, places"}

# Core parts of the app without a switch of their own, and so no way to switch them off: name | place | what it is for | addresses (pattern)
CORE = r"""
Posts|Feed|Photo, video and text posts|^/posts(/\{pid\})?$
Feed|Feed|The home feed|^/feed(/v2)?$
Flicks|Posts and video|Short videos, full screen (the feed, video only)|^/feed/v2$
Blinks|Blinks|Pictures and videos that end after 24 hours|^/sparks(/\{sid\}/(view|viewers|reply))?$
Follow|Profile|Follow people (edges, kind follow)|^/edges/|^/users/\{uid\}/(followers|following)$|^/follow
Profiles|Profile|A person's page|^/users/\{uid\}(/profile)?$|^/me/profile
Messages|Messages|Glow messages and Hush chats|^/chats/\{cid\}(/messages)?$|^/chat/(threads|conversations)
Save and Collections|Collections|Save posts and file them (Save Stack)|^/(me/)?(saves?|stacks?|collections)\b
Notices|Notifications|List of notices|^/(me/)?(notices|notifications)\b
Block and restrict|Safety and account|Keep people away (edges, kinds block and restrict)|^/edges/|^/me/blocked$
Sign-in and account|Safety and account|Create an account and sign in|^/auth/
"""
