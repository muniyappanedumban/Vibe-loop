// Live engines: the shop and the food. The words of their pages, in this phone's language.
import { t as $t } from '../../../lib/config';
import type { LiveWords } from './words';
const K = 'app.components.engines.live27.shop.';
export const shopWords = (): LiveWords => ({
  /** the name of each admin value as a person sees it, by setting */
  label: {
    doorClockCount: $t(K + 'l_doorClockCount', 'What the big number counts'), partyNight: $t(K + 'l_partyNight', 'Night'), partyPeople: $t(K + 'l_partyPeople', 'People'),
    partyDrinks: $t(K + 'l_partyDrinks', 'Drinks for ten people'), partySnacks: $t(K + 'l_partySnacks', 'Snacks (%)'), aisleDrift: $t(K + 'l_aisleDrift', 'Walking by itself'),
    aisleNeon: $t(K + 'l_aisleNeon', 'Neon'), streetSpeed: $t(K + 'l_streetSpeed', 'How fast the windows light'), fridgeSpeed: $t(K + 'l_fridgeSpeed', 'Speed of the light'),
    fridgeMissing: $t(K + 'l_fridgeMissing', 'Most things missing'), cartBeatSpeed: $t(K + 'l_cartBeatSpeed', 'Beats a minute'), duelSpeed: $t(K + 'l_duelSpeed', 'Speed'),
    unboxInside: $t(K + 'l_unboxInside', 'Inside, without a photo'), apartGap: $t(K + 'l_apartGap', 'Gap between the parts'), apartTurn: $t(K + 'l_apartTurn', 'Slow turn'),
    cravePull: $t(K + 'l_cravePull', 'Pull of the finger'), craveVeg: $t(K + 'l_craveVeg', 'Vegetarian only'), surpriseVeg: $t(K + 'l_surpriseVeg', 'Vegetarian only'),
    surpriseSteam: $t(K + 'l_surpriseSteam', 'Steam'), warmMinutes: $t(K + 'l_warmMinutes', 'Minutes on the picture'), citySpeed: $t(K + 'l_citySpeed', 'Flight speed'),
    cityGlow: $t(K + 'l_cityGlow', 'What glows brighter'), tableTurns: $t(K + 'l_tableTurns', 'How long it spins'), flameDish: $t(K + 'l_flameDish', 'Dish'),
    flameHeight: $t(K + 'l_flameHeight', 'Height of the fire'), pauseHold: $t(K + 'l_pauseHold', 'How long to hold'), hourRain: $t(K + 'l_hourRain', 'Rain outside'),
    hourRoom: $t(K + 'l_hourRoom', 'How close the room is'),
  },
  /** a field a person types into, by its `what` */
  typed: { present: $t(K + 'f_present', 'Note inside') },
  /** what the page draws itself: its English and ours */
  drawn: {
    'Time gone': $t(K + 'p0_time_gone', 'Time gone'), 'Time left': $t(K + 'p1_time_left', 'Time left'), 'about, until your door': $t(K + 'p2_about_until_your', 'about, until your door'),
    'until it stopped': $t(K + 'p3_until_it_stopped', 'until it stopped'), 'from order to door': $t(K + 'p4_from_order_to', 'from order to door'), 'since you ordered': $t(K + 'p5_since_you_ordered', 'since you ordered'),
    'The next time is not known yet': $t(K + 'p6_the_next_time', 'The next time is not known yet'), '{d} days {h} h': $t(K + 'p7_days_h', '{d} days {h} h'), 'Film night': $t(K + 'p8_film_night', 'Film night'),
    Birthday: $t(K + 'p9_birthday', 'Birthday'), 'Match day': $t(K + 'p10_match_day', 'Match day'), '{n} people': $t(K + 'p11_people', '{n} people'),
    'About enough. A rule of thumb, not a promise.': $t(K + 'p12_about_enough_a', 'About enough. A rule of thumb, not a promise.'), Pink: $t(K + 'p13_pink', 'Pink'), Blue: $t(K + 'p14_blue', 'Blue'),
    Lime: $t(K + 'p15_lime', 'Lime'), 'Swipe up to walk, tap what you want': $t(K + 'p16_swipe_up_to', 'Swipe up to walk, tap what you want'), '{a} of {b} so far': $t(K + 'p17_of_so_far', '{a} of {b} so far'),
    'and {n} more': $t(K + 'p18_and_more', 'and {n} more'), You: $t(K + 'p19_you', 'You'), Leave: $t(K + 'p20_leave', 'Leave'),
    'Join the street': $t(K + 'p21_join_the_street', 'Join the street'), 'Enough people. Each orders on their own.': $t(K + 'p22_enough_people_each', 'Enough people. Each orders on their own.'), 'This one has ended': $t(K + 'p23_this_one_has', 'This one has ended'),
    'No recipe fits this yet': $t(K + 'p24_no_recipe_fits', 'No recipe fits this yet'), 'No recipes here yet': $t(K + 'p25_no_recipes_here', 'No recipes here yet'), 'Add one more thing you have': $t(K + 'p26_add_one_more', 'Add one more thing you have'),
    'Missing: {a}': $t(K + 'p27_missing', 'Missing: {a}'), 'You have everything': $t(K + 'p28_you_have_everything', 'You have everything'), Next: $t(K + 'p29_next', 'Next'),
    '{n} things from your cart are playing': $t(K + 'p30_things_from_your', '{n} things from your cart are playing'), 'the same': $t(K + 'p31_the_same', 'the same'), 'What the shops say': $t(K + 'p32_what_the_shops', 'What the shops say'),
    Level: $t(K + 'p33_level', 'Level'), 'You choose': $t(K + 'p34_you_choose', 'You choose'), 'Ahead in {a} of {b}. You choose.': $t(K + 'p35_ahead_in_of', 'Ahead in {a} of {b}. You choose.'),
    'Tap to see it again': $t(K + 'p36_tap_to_see', 'Tap to see it again'), Headphones: $t(K + 'p37_headphones', 'Headphones'), Camera: $t(K + 'p38_camera', 'Camera'),
    Helmet: $t(K + 'p39_helmet', 'Helmet'), Flowers: $t(K + 'p40_flowers', 'Flowers'), 'Cut the tape': $t(K + 'p41_cut_the_tape', 'Cut the tape'),
    'Tap to close it again': $t(K + 'p42_tap_to_close', 'Tap to close it again'), 'left out': $t(K + 'p43_left_out', 'left out'), 'Tap a part to leave it out': $t(K + 'p44_tap_a_part', 'Tap a part to leave it out'),
    'Pull up to open': $t(K + 'p45_pull_up_to', 'Pull up to open'), Momo: $t(K + 'p46_momo', 'Momo'), Ramen: $t(K + 'p47_ramen', 'Ramen'),
    Biryani: $t(K + 'p48_biryani', 'Biryani'), Dosa: $t(K + 'p49_dosa', 'Dosa'), Samosa: $t(K + 'p50_samosa', 'Samosa'),
    Pizza: $t(K + 'p51_pizza', 'Pizza'), Sundae: $t(K + 'p52_sundae', 'Sundae'), Jalebi: $t(K + 'p53_jalebi', 'Jalebi'),
    Popcorn: $t(K + 'p54_popcorn', 'Popcorn'), Burger: $t(K + 'p55_burger', 'Burger'), 'Filter coffee': $t(K + 'p56_filter_coffee', 'Filter coffee'),
    soft: $t(K + 'p57_soft', 'soft'), crunchy: $t(K + 'p58_crunchy', 'crunchy'), fire: $t(K + 'p59_fire', 'fire'),
    calm: $t(K + 'p60_calm', 'calm'), 'Put a finger on your craving': $t(K + 'p61_put_a_finger', 'Put a finger on your craving'), 'No dish here is marked vegetarian': $t(K + 'p62_no_dish_here', 'No dish here is marked vegetarian'),
    'Tap for another surprise': $t(K + 'p63_tap_for_another', 'Tap for another surprise'), 'Slowly…': $t(K + 'p64_slowly', 'Slowly…'), 'Lift the lid': $t(K + 'p65_lift_the_lid', 'Lift the lid'),
    'after {n} minutes': $t(K + 'p66_after_minutes', 'after {n} minutes'), '{n} minutes since it was packed': $t(K + 'p67_minutes_since_it', '{n} minutes since it was packed'), packed: $t(K + 'p68_packed', 'packed'),
    'on its way': $t(K + 'p69_on_its_way', 'on its way'), 'at your door': $t(K + 'p70_at_your_door', 'at your door'), '{n} min': $t(K + 'p71_min', '{n} min'),
    'The colour shows time gone, not a measured heat': $t(K + 'p72_the_colour_shows', 'The colour shows time gone, not a measured heat'), 'Slide along the line': $t(K + 'p73_slide_along_the', 'Slide along the line'), Near: $t(K + 'p74_near', 'Near'),
    Fast: $t(K + 'p75_fast', 'Fast'), '{n} open now': $t(K + 'p76_open_now', '{n} open now'), Open: $t(K + 'p77_open', 'Open'),
    'Tap a person to share the front dish': $t(K + 'p78_tap_a_person', 'Tap a person to share the front dish'), 'Nobody shares this one yet. Tap a person.': $t(K + 'p79_nobody_shares_this', 'Nobody shares this one yet. Tap a person.'), Calm: $t(K + 'p80_calm', 'Calm'),
    Warm: $t(K + 'p81_warm', 'Warm'), Hot: $t(K + 'p82_hot', 'Hot'), 'Very hot': $t(K + 'p83_very_hot', 'Very hot'),
    Volcano: $t(K + 'p84_volcano', 'Volcano'), 'Level {a} of {b}': $t(K + 'p85_level_of', 'Level {a} of {b}'), 'In this post': $t(K + 'p86_in_this_post', 'In this post'),
    'Out of stock': $t(K + 'p87_out_of_stock', 'Out of stock'), 'Hold to open': $t(K + 'p88_hold_to_open', 'Hold to open'), 'First light, first cup': $t(K + 'p89_first_light_first', 'First light, first cup'),
    'The city wakes up crisp': $t(K + 'p90_the_city_wakes', 'The city wakes up crisp'), 'A lunch that needs a nap': $t(K + 'p91_a_lunch_that', 'A lunch that needs a nap'), 'Four o’clock and fried': $t(K + 'p92_four_oclock_and', 'Four o’clock and fried'),
    'Friends are on the stairs': $t(K + 'p93_friends_are_on', 'Friends are on the stairs'), 'Quiet, hot, yours': $t(K + 'p94_quiet_hot_yours', 'Quiet, hot, yours'), 'Nobody saw you at one': $t(K + 'p95_nobody_saw_you', 'Nobody saw you at one'),
    'Three am is for sugar': $t(K + 'p96_three_am_is', 'Three am is for sugar'), 'Nothing is made at this hour': $t(K + 'p97_nothing_is_made', 'Nothing is made at this hour'), 'Turn the clock with a finger': $t(K + 'p98_turn_the_clock', 'Turn the clock with a finger'),
    '{n} dishes now': $t(K + 'p99_dishes_now', '{n} dishes now'), 'Not chosen yet': $t(K + 'p_not_chosen', 'Not chosen yet'), 'about, until you collect it': $t(K + 'p_until_collect', 'about, until you collect it'),
    'from order to pick-up': $t(K + 'p_to_pick_up', 'from order to pick-up'), collected: $t(K + 'p_collected', 'collected'),
  },
});
