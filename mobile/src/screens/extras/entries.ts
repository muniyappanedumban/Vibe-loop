// What Glow Extras / Hush Extras list from batches 2-17. Plain data, apart from the pages (B2.tsx ... B17.tsx): the list is needed at once, a page only when it is opened.
export type AddonEntry = { route: string; title: string; sub: string; icon: string; module: 'glow' | 'hush'; flag?: string; needsConv?: boolean };
const E2: AddonEntry[] = [
  { route: 'VibeMeter', title: 'Vibe Meter', sub: 'Rate how posts made you feel, 0–100', icon: 'motion', module: 'glow', flag: 'glow.vibeMeter' },
  { route: 'StreakGarden', title: 'Flamegrove', sub: 'Daily activity grows your plant', icon: 'flame', module: 'glow', flag: 'glow.streakGarden' },
  { route: 'MicroChallenges', title: 'Micro Challenges', sub: 'Weekly challenge · enter and upvote', icon: 'trophy', module: 'glow', flag: 'glow.microChallenges' },
  { route: 'SpotlightWall', title: 'Fame', sub: 'Featured creators to follow', icon: 'star', module: 'glow', flag: 'glow.spotlightWall' },
  { route: 'HotTakeDuels', title: 'Hot Take Duels', sub: 'Pick a side, argue it in one line', icon: 'comment', module: 'glow', flag: 'glow.hotTakeDuels' },
  { route: 'GratitudeJar', title: 'Gratitude Jar', sub: 'Private daily gratitude + monthly recap', icon: 'heart', module: 'glow', flag: 'glow.gratitudeJar' },
];
const E3: AddonEntry[] = [
  { route: 'LocalPulse', title: 'Local Pulse', sub: 'Quick updates tagged to your area — they fade in hours', icon: 'compass', module: 'glow', flag: 'glow.localPulse' },
  { route: 'SkillSwapBoard', title: 'Skill Swap Board', sub: 'Teach what you know, learn what you don’t', icon: 'bulb', module: 'glow', flag: 'glow.skillSwap' },
  { route: 'AskBox', title: 'Ask Box', sub: 'Get questions, answer the best ones publicly', icon: 'comment', module: 'glow', flag: 'glow.askBox' },
  { route: 'MemoryLane', title: 'Memory Lane', sub: 'Your posts from this day in years past', icon: 'clock', module: 'glow', flag: 'glow.memoryLane' },
  { route: 'GoalLadder', title: 'Goal Ladder', sub: 'Public goals, milestone by milestone — friends cheer', icon: 'trophy', module: 'glow', flag: 'glow.goalLadder' },
  { route: 'WishShelf', title: 'Wish Shelf', sub: 'A wishlist friends can secretly claim', icon: 'gift', module: 'glow', flag: 'glow.wishShelf' },
];
const E4: AddonEntry[] = [
  { route: 'PhotoPrompt', title: 'Photo Prompt', sub: 'A new photo theme every week · enter and vote', icon: 'camera', module: 'glow', flag: 'glow.photoPrompt' },
  { route: 'MentorMatch', title: 'Mentor Match', sub: 'Find a mentor or become one, by topic', icon: 'users', module: 'glow', flag: 'glow.mentorMatch' },
  { route: 'HiddenGems', title: 'Hidden Gems', sub: 'Local places worth knowing · upvote favourites', icon: 'pin', module: 'glow', flag: 'glow.hiddenGems' },
  { route: 'RecipeBox', title: 'Recipe Box', sub: 'Share recipes, save others’, log what you cook', icon: 'flame', module: 'glow', flag: 'glow.recipeBox' },
  { route: 'BookNook', title: 'Book Nook', sub: 'Your reading log · see what your friends read', icon: 'book', module: 'glow', flag: 'glow.bookNook' },
  { route: 'MeetupBoard', title: 'Meetup Board', sub: 'Small local meetups with RSVP and waitlist', icon: 'calendar', module: 'glow', flag: 'glow.meetupBoard' },
];
const E5: AddonEntry[] = [
  { route: 'CollabCanvas', title: 'Collab Canvas', sub: 'Write a board with up to 8 co-authors, tile by tile', icon: 'layers', module: 'glow', flag: 'glow.collabCanvas' },
  { route: 'OfficeHours', title: 'Creator Office Hours', sub: 'Book a slot with creators you follow', icon: 'calendar', module: 'glow', flag: 'glow.officeHours' },
  { route: 'FanMissions', title: 'Fan Missions', sub: 'Complete creator quests, climb their board', icon: 'flag', module: 'glow', flag: 'glow.fanMissions' },
  { route: 'MoodboardPins', title: 'Moodboard Pins', sub: 'Your photos + notes in named boards', icon: 'palette', module: 'glow', flag: 'glow.moodboards' },
  { route: 'TimeLockPolls', title: 'Time-Lock Polls', sub: 'Results stay sealed until the reveal', icon: 'clock', module: 'glow', flag: 'glow.timeLockPolls' },
  { route: 'ThankYouStories', title: 'Thankyous', sub: 'Public thanks, shown once they approve', icon: 'gift', module: 'glow', flag: 'glow.thankYouStories' },
];
const E6: AddonEntry[] = [
  { route: 'CheckInCircle', title: 'Check-in Circle', sub: 'A daily mood check-in for group chats', icon: 'smile', module: 'hush', flag: 'hush.checkInCircle', needsConv: true },
  { route: 'PlanBoard', title: 'Plan Board', sub: 'Shared plans with RSVPs', icon: 'calendar', module: 'hush', flag: 'hush.planBoard', needsConv: true },
  { route: 'BirthdayBuddy', title: 'Birthday Buddy', sub: 'Never miss a birthday in the chat', icon: 'gift', module: 'hush', flag: 'hush.birthdayBuddy', needsConv: true },
  { route: 'RideRota', title: 'Ride Rota', sub: 'Who’s driving and who’s riding', icon: 'compass', module: 'hush', flag: 'hush.rideRota', needsConv: true },
  { route: 'DecisionDice', title: 'Decision Dice', sub: 'Vote or roll to decide', icon: 'bolt', module: 'hush', flag: 'hush.decisionDice', needsConv: true },
  { route: 'GiftPool', title: 'Gift Pool', sub: 'Pledge toward a group gift', icon: 'heart', module: 'hush', flag: 'hush.giftPool', needsConv: true },
];
const E7: AddonEntry[] = [
  { route: 'ChoreRotation', title: 'Chore Rotation', sub: 'Take turns on chores — done passes it on', icon: 'loops', module: 'hush', flag: 'hush.choreRotation', needsConv: true },
  { route: 'WatchQueue', title: 'Watch Queue', sub: 'Shared watch list with votes and ratings', icon: 'film', module: 'hush', flag: 'hush.watchQueue', needsConv: true },
  { route: 'SecretSanta', title: 'Secret Santa', sub: 'Gift draw for group chats', icon: 'gift', module: 'hush', flag: 'hush.secretSanta', needsConv: true },
  { route: 'LendLog', title: 'Lend Log', sub: 'Track what you lent and borrowed', icon: 'book', module: 'hush', flag: 'hush.lendLog', needsConv: true },
  { route: 'HabitBuddies', title: 'Habit Buddies', sub: 'Share a daily habit and a joint streak', icon: 'flame', module: 'hush', flag: 'hush.habitBuddies' },
  { route: 'TripPlanner', title: 'Trip Planner', sub: 'Day-by-day itinerary for the chat', icon: 'compass', module: 'hush', flag: 'hush.tripPlanner', needsConv: true },
];
const E8: AddonEntry[] = [
  { route: 'EmergencyCard', title: 'Emergency Card', sub: 'Blood group, allergies and contacts — only for friends you pick', icon: 'shield', module: 'hush', flag: 'hush.emergencyCard' },
  { route: 'RemindThem', title: 'Remind Them', sub: 'Schedule a nudge to a friend at the right moment', icon: 'bell', module: 'hush', flag: 'hush.remindThem' },
  { route: 'MeetingNotes', title: 'Meeting Notes', sub: 'Chat notes with action items for each member', icon: 'book', module: 'hush', flag: 'hush.meetingNotes', needsConv: true },
  { route: 'MemoryJar', title: 'Memory Jar', sub: 'Keep the chat’s favourite messages in one jar', icon: 'bookmark', module: 'hush', flag: 'hush.memoryJar', needsConv: true },
  { route: 'KindnessStreak', title: 'Kindflame', sub: 'A kind note a day — keep the flame going with each friend', icon: 'flame', module: 'hush', flag: 'hush.kindnessStreak' },
  { route: 'QuietReply', title: 'Quiet Reply', sub: 'An away note your 1:1 chats see during your quiet hours', icon: 'clock', module: 'hush', flag: 'hush.quietReply' },
];
const E9: AddonEntry[] = [
  { route: 'ConfessionBox', title: 'Confession Box', sub: 'Notes without names in a group chat', icon: 'lock', module: 'hush', flag: 'hush.confessionBox', needsConv: true },
  { route: 'TimeZoneBoard', title: 'Time Zone Board', sub: "Everyone's local time + overlap hours", icon: 'globe', module: 'hush', flag: 'hush.timeZoneBoard', needsConv: true },
  { route: 'ReadLaterShelf', title: 'Read-Later Shelf', sub: 'Save links for the chat, mark read', icon: 'bookmark', module: 'hush', flag: 'hush.readLaterShelf', needsConv: true },
  { route: 'StudySprint', title: 'Study Sprint', sub: '25/50-min focus sprints + weekly board', icon: 'clock', module: 'hush', flag: 'hush.studySprint', needsConv: true },
  { route: 'SharedBudget', title: 'Shared Budget', sub: 'Category limits, log spends together', icon: 'wallet', module: 'hush', flag: 'hush.sharedBudget', needsConv: true },
  { route: 'VoteToPin', title: 'Vote to Pin', sub: 'Half the chat agrees → pinned note', icon: 'pin', module: 'hush', flag: 'hush.voteToPin', needsConv: true },
];
const E10: AddonEntry[] = [
  { route: 'SunriseNotes', title: 'Sunrise Notes', sub: 'A note that appears on your profile at sunrise', icon: 'spark', module: 'glow', flag: 'glow.sunriseNotes' },
  { route: 'RemixRelays', title: 'Remix Relay', sub: 'Chain stories, one line each', icon: 'link', module: 'glow', flag: 'glow.remixRelay' },
  { route: 'NeighbourNod', title: 'Neighbour Nod', sub: 'Nod at neighbours; you both see it if it is mutual', icon: 'pin', module: 'glow', flag: 'glow.neighbourNod' },
  { route: 'CreatorPollsBoard', title: 'Creator Polls Board', sub: 'Pin questions, fans vote, post the outcome', icon: 'chart', module: 'glow', flag: 'glow.creatorPollsBoard' },
  { route: 'ComplimentCards', title: 'Compliment Cards', sub: 'Cards for friends, shown on their shelf', icon: 'gift', module: 'glow', flag: 'glow.complimentCards' },
  { route: 'EventCountdowns', title: 'Event Countdowns', sub: 'Count down to events, remind followers', icon: 'calendar', module: 'glow', flag: 'glow.eventCountdowns' },
];
const E11: AddonEntry[] = [
  { route: 'PlaylistPins', title: 'Playlist Pins', sub: 'Pin songs with a mood · top pins this week', icon: 'music', module: 'glow', flag: 'glow.playlistPins' },
  { route: 'TwoTruthsGame', title: 'Two-Truths Game', sub: 'Two truths, one lie — Fans guess', icon: 'bulb', module: 'glow', flag: 'glow.twoTruths' },
  { route: 'BucketBoard', title: 'Bucket Board', sub: 'Public bucket list · done with a photo', icon: 'check', module: 'glow', flag: 'glow.bucketBoard' },
  { route: 'ThrowbackThursday', title: 'Throwback Thursday', sub: 'Weekly prompt · bring back an old post', icon: 'undo', module: 'glow', flag: 'glow.throwbackThursday' },
  { route: 'VibeSwap', title: 'Vibe Swap', sub: 'Monthly random partner · swap a recommendation', icon: 'gift', module: 'glow', flag: 'glow.vibeSwap' },
  { route: 'ShoutoutSwap', title: 'Shoutout Swap', sub: 'Trade shoutouts with creators your size', icon: 'star', module: 'glow', flag: 'glow.shoutoutSwap' },
];
const E12: AddonEntry[] = [
  { route: 'FitCheck', title: 'Fit Check', sub: 'Post your outfit · rated on style, colour, vibe', icon: 'camera', module: 'glow', flag: 'glow.fitCheck' },
  { route: 'StudyNotesExchange', title: 'Study Notes', sub: 'Share notes with Fans · save and upvote', icon: 'book', module: 'glow', flag: 'glow.studyNotes' },
  { route: 'PetCorner', title: 'Pet Corner', sub: 'Pet profiles · follow · Pet of the Week', icon: 'heart', module: 'glow', flag: 'glow.petCorner' },
  { route: 'LocalDealsBoard', title: 'Local Deals', sub: 'Neighbourhood offers that expire on their own', icon: 'shop', module: 'glow', flag: 'glow.localDeals' },
  { route: 'DailyDoodlePrompt', title: 'Daily Doodle', sub: 'One word a day — draw it and share', icon: 'palette', module: 'glow', flag: 'glow.dailyDoodle' },
  { route: 'CreatorMilestones', title: 'Creator Milestones', sub: '100 / 1k / 10k Fan cards to cheer', icon: 'trophy', module: 'glow', flag: 'glow.creatorMilestones' },
];
const E13: AddonEntry[] = [
  { route: 'CuriousCorner', title: 'Curious Corner', sub: 'Ask the community · best answers earn points', icon: 'bulb', module: 'glow', flag: 'glow.curiousCorner' },
  { route: 'WanderLists', title: 'Wander Lists', sub: 'Curated routes through a city — follow one', icon: 'compass', module: 'glow', flag: 'glow.wanderLists' },
  { route: 'TongueSwap', title: 'Tongue Swap', sub: 'Find a language exchange buddy', icon: 'globe', module: 'glow', flag: 'glow.tongueSwap' },
  { route: 'LendAHand', title: 'Lend-a-Hand', sub: 'Volunteer near you or ask for help', icon: 'heart', module: 'glow', flag: 'glow.lendAHand' },
];
const E14: AddonEntry[] = [
  { route: 'HushNightOwl', title: 'Night Owl Mode', sub: 'Hold chat alerts at night, get one digest after', icon: 'clock', module: 'hush', flag: 'hush.nightOwl' },
  { route: 'HushGroupRoles', title: 'Group Roles', sub: 'Treasurer, Planner, DJ — roles in group chats', icon: 'users', module: 'hush', flag: 'hush.groupRoles', needsConv: true },
  { route: 'HushShopList', title: 'Shared Shopping List', sub: 'One list, quantities and who bought it', icon: 'shop', module: 'hush', flag: 'hush.shopList', needsConv: true },
  { route: 'HushDeadlinePolls', title: 'Polls with Deadlines', sub: 'Polls that close themselves and post the result', icon: 'chart', module: 'hush', flag: 'hush.deadlinePolls', needsConv: true },
  { route: 'HushVoiceNoteNotes', title: 'Voice Note Notes', sub: 'Add a written summary to your voice notes', icon: 'mic', module: 'hush', flag: 'hush.voiceNoteNotes', needsConv: true },
  { route: 'HushChatStreak', title: 'Chatflame', sub: 'Days in a row you both kept talking', icon: 'flame', module: 'hush', flag: 'hush.chatStreak', needsConv: true },
];
const E15: AddonEntry[] = [
  { route: 'ExpenseCards', title: 'Expense Cards', sub: 'Payee cards your chat can copy', icon: 'wallet', module: 'hush', flag: 'hush.expenseCards', needsConv: true },
  { route: 'HouseRules', title: 'House Rules', sub: 'Group rules everyone acknowledges', icon: 'book', module: 'hush', flag: 'hush.houseRules', needsConv: true },
  { route: 'PlaceNoteDrop', title: 'Place note', sub: '“At the cafe until 6” — then it fades', icon: 'pin', module: 'hush', flag: 'hush.placeNoteDrop', needsConv: true },
  { route: 'CountdownTogether', title: 'Countdown Together', sub: 'Count down to a moment as a chat', icon: 'clock', module: 'hush', flag: 'hush.countdownTogether', needsConv: true },
  { route: 'WakeUpBuddy', title: 'Wake-up Buddy', sub: 'Wake a friend, grow on-time streaks', icon: 'bell', module: 'hush', flag: 'hush.wakeUpBuddy' },
  { route: 'GratitudeRound', title: 'Gratitude Round', sub: 'A weekly appreciation round for groups', icon: 'heart', module: 'hush', flag: 'hush.gratitudeRound', needsConv: true },
];
const E16: AddonEntry[] = [
  { route: 'RecipeSwap', title: 'Recipe Swap', sub: 'Share recipe cards in a chat; save the good ones', icon: 'book', module: 'hush', flag: 'hush.recipeSwap', needsConv: true },
  { route: 'WorkoutPair', title: 'Workout Pair', sub: 'Log workouts with a friend; weekly totals side by side', icon: 'flame', module: 'hush', flag: 'hush.workoutPair', needsConv: true },
  { route: 'PackingKits', title: 'Packing Kits', sub: 'Reusable packing lists, ticked off together', icon: 'archive', module: 'hush', flag: 'hush.packingKits', needsConv: true },
  { route: 'MoodWeather', title: 'Mood Weather', sub: 'Sunny to stormy — the group’s mood forecast', icon: 'smile', module: 'hush', flag: 'hush.moodWeather', needsConv: true },
  { route: 'NightQuestion', title: 'Question of the Night', sub: 'A nightly question; answers unlock together', icon: 'comment', module: 'hush', flag: 'hush.nightQuestion', needsConv: true },
  { route: 'LostFoundBoard', title: 'Lost & Found', sub: 'Post lost and found items in a group', icon: 'search', module: 'hush', flag: 'hush.lostFound', needsConv: true },
];
const E17: AddonEntry[] = [
  { route: 'SilentCheck', title: 'Silent Check', sub: 'Ask a friend “are you ok?” in one tap', icon: 'shield', module: 'hush', flag: 'hush.silentCheck' },
  { route: 'SharedNotesPad', title: 'Shared Notes Pad', sub: 'One shared pad for the whole chat', icon: 'text', module: 'hush', flag: 'hush.sharedNotesPad', needsConv: true },
  { route: 'GroupAnniversary', title: 'Group Anniversary', sub: 'Celebrate the day your group began', icon: 'gift', module: 'hush', flag: 'hush.groupAnniversary', needsConv: true },
  { route: 'PollOfPlans', title: 'Poll of Plans', sub: 'Find the time that works for everyone', icon: 'calendar', module: 'hush', flag: 'hush.pollOfPlans', needsConv: true },
];
export const ENTRIES: AddonEntry[] = [...E2, ...E3, ...E4, ...E5, ...E6, ...E7, ...E8, ...E9, ...E10, ...E11, ...E12, ...E13, ...E14, ...E15, ...E16, ...E17];
