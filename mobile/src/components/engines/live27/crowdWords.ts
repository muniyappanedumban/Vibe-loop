// Live engines: the crowd and the talk. The words of their pages, in this phone's language.
import { t as $t } from '../../../lib/config';
import type { LiveWords } from './words';
const K = 'app.components.engines.live27.crowd.';
export const crowdWords = (): LiveWords => ({
  /** the name of each admin value as a person sees it, by setting */
  label: {
    crowdColour: $t(K + 'l_crowdColour', 'Light'), crowdTwinkle: $t(K + 'l_crowdTwinkle', 'Twinkle'), skylineHour: $t(K + 'l_skylineHour', 'Hour of the day'),
    skylineTurn: $t(K + 'l_skylineTurn', 'Flight speed'), skylineDays: $t(K + 'l_skylineDays', 'Messages of the last'), dialStatic: $t(K + 'l_dialStatic', 'Static'),
    dialMost: $t(K + 'l_dialMost', 'Stations'), liquidDrops: $t(K + 'l_liquidDrops', 'Drops for a new vote'), liquidWaves: $t(K + 'l_liquidWaves', 'Waves'),
    chargeGoal: $t(K + 'l_chargeGoal', 'Reactions for a full core'), chargeBurst: $t(K + 'l_chargeBurst', 'Burst'), radarMost: $t(K + 'l_radarMost', 'Rooms'),
    radarWaves: $t(K + 'l_radarWaves', 'Waves of the rooms'), curtainMost: $t(K + 'l_curtainMost', 'Curtains'), curtainSpeed: $t(K + 'l_curtainSpeed', 'Curtain speed'),
    mosaicMatch: $t(K + 'l_mosaicMatch', 'Colour match'), mosaicAcross: $t(K + 'l_mosaicAcross', 'Pictures across'), stormWind: $t(K + 'l_stormWind', 'Wind'), stormMost: $t(K + 'l_stormMost', 'Topics'),
    floorMost: $t(K + 'l_floorMost', 'Most people drawn'), floorSecs: $t(K + 'l_floorSecs', 'Seconds for each argument'), lensRound: $t(K + 'l_lensRound', 'Lens size'),
    galaxyMost: $t(K + 'l_galaxyMost', 'Most stars'), galaxyTilt: $t(K + 'l_galaxyTilt', 'Tilt'), clashLights: $t(K + 'l_clashLights', 'Lights for a new vote'),
    umpireSpeed: $t(K + 'l_umpireSpeed', 'Ball speed'), umpireScore: $t(K + 'l_umpireScore', 'Keep the score'), nextBallSpeed: $t(K + 'l_nextBallSpeed', 'Speed'),
    nextBallStyle: $t(K + 'l_nextBallStyle', 'Batting'), sixtyBeat: $t(K + 'l_sixtyBeat', 'Beats a minute'), sixtyMood: $t(K + 'l_sixtyMood', 'Mood'),
    seatSecs: $t(K + 'l_seatSecs', 'Seconds for an answer'), seatMost: $t(K + 'l_seatMost', 'Questions in the air'),
  },
  /** a field a person types into, by its `what` */
  typed: {},
  /** what the page draws itself: its English and ours */
  drawn: {
    'Pink': $t(K + 'p_pink', 'Pink'), 'Blue': $t(K + 'p_blue', 'Blue'), 'Tap to send a wave through the lights': $t(K + 'p_tap_to_send_a', 'Tap to send a wave through the lights'),
    '{n} messages': $t(K + 'p_n_messages', '{n} messages'), 'Tap for the next': $t(K + 'p_tap_for_the_next', 'Tap for the next'), '7 days': $t(K + 'p_7_days', '7 days'),
    '30 days': $t(K + 'p_30_days', '30 days'), '90 days': $t(K + 'p_90_days', '90 days'), 'Listen': $t(K + 'p_listen', 'Listen'), 'Watch': $t(K + 'p_watch', 'Watch'),
    '{n} of {m} live now': $t(K + 'p_n_of_m_live', '{n} of {m} live now'), '{n} votes': $t(K + 'p_n_votes', '{n} votes'), 'Vote to see the result': $t(K + 'p_vote_to_see_the', 'Vote to see the result'),
    'The result is not shown': $t(K + 'p_the_result_is_not', 'The result is not shown'), 'Your vote': $t(K + 'p_your_vote', 'Your vote'),
    'Full! This live did it together.': $t(K + 'p_full_this_live_did', 'Full! This live did it together.'), '{n} of {m} reactions': $t(K + 'p_n_of_m_reactions', '{n} of {m} reactions'),
    '{n} in a row': $t(K + 'p_n_in_a_row', '{n} in a row'), 'Tap the core to send a heart': $t(K + 'p_tap_the_core_to', 'Tap the core to send a heart'),
    'Move the white dot': $t(K + 'p_move_the_white_dot', 'Move the white dot'), 'Go in': $t(K + 'p_go_in', 'Go in'), 'Pick without looking': $t(K + 'p_pick_without_looking', 'Pick without looking'),
    'Three hints, no title': $t(K + 'p_three_hints_no_title', 'Three hints, no title'), 'Open the curtain': $t(K + 'p_open_the_curtain', 'Open the curtain'),
    'Tap a curtain to vote': $t(K + 'p_tap_a_curtain_to', 'Tap a curtain to vote'), 'The curtain is open': $t(K + 'p_the_curtain_is_open', 'The curtain is open'),
    'Close it again': $t(K + 'p_close_it_again', 'Close it again'), '{n} people, one picture': $t(K + 'p_n_people_one_picture', '{n} people, one picture'),
    'Drag to look around, tap to zoom out': $t(K + 'p_drag_to_look_around', 'Drag to look around, tap to zoom out'), 'Tap to zoom in': $t(K + 'p_tap_to_zoom_in', 'Tap to zoom in'),
    '{n} people saw posts about it': $t(K + 'p_n_people_saw_posts', '{n} people saw posts about it'), 'See the posts': $t(K + 'p_see_the_posts', 'See the posts'),
    'Tap a storm to enter': $t(K + 'p_tap_a_storm_to', 'Tap a storm to enter'), 'Something is hidden here': $t(K + 'p_something_is_hidden_here', 'Something is hidden here'),
    '{n} replies shown here': $t(K + 'p_n_replies_shown', '{n} replies shown here'), 'around a post by {name}': $t(K + 'p_around_a_post_by', 'around a post by {name}'),
    'Tap the one you like more': $t(K + 'p_tap_the_one_you', 'Tap the one you like more'), 'Level': $t(K + 'p_level', 'Level'),
    'The crowd leans this way': $t(K + 'p_the_crowd_leans_this', 'The crowd leans this way'), 'A game, not a real match': $t(K + 'p_a_game_not_a', 'A game, not a real match'),
    'Out or not out?': $t(K + 'p_out_or_not_out', 'Out or not out?'), 'Ball tracking': $t(K + 'p_ball_tracking', 'Ball tracking'),
    'Say it before the replay': $t(K + 'p_say_it_before_the', 'Say it before the replay'), 'Pitching': $t(K + 'p_pitching', 'Pitching'), 'In line': $t(K + 'p_in_line', 'In line'),
    'Outside leg': $t(K + 'p_outside_leg', 'Outside leg'), 'Outside off': $t(K + 'p_outside_off', 'Outside off'), 'Impact': $t(K + 'p_impact', 'Impact'), 'Outside': $t(K + 'p_outside', 'Outside'),
    'Wickets': $t(K + 'p_wickets', 'Wickets'), 'Missing': $t(K + 'p_missing', 'Missing'), 'Umpire’s call': $t(K + 'p_umpires_call', 'Umpire’s call'), 'Hitting': $t(K + 'p_hitting', 'Hitting'),
    'UMPIRE’S CALL': $t(K + 'p_umpires_call_2', 'UMPIRE’S CALL'), 'OUT': $t(K + 'p_out', 'OUT'), 'NOT OUT': $t(K + 'p_not_out', 'NOT OUT'),
    'You did not say': $t(K + 'p_you_did_not_say', 'You did not say'), 'Too close. Nobody loses.': $t(K + 'p_too_close_nobody_loses', 'Too close. Nobody loses.'),
    'You were right': $t(K + 'p_you_were_right', 'You were right'), 'The ball fooled you': $t(K + 'p_the_ball_fooled_you', 'The ball fooled you'), 'Not out': $t(K + 'p_not_out_2', 'Not out'),
    'Out': $t(K + 'p_out_2', 'Out'), 'Dot': $t(K + 'p_dot', 'Dot'), '1 or 2': $t(K + 'p_1_or_2', '1 or 2'), 'Four': $t(K + 'p_four', 'Four'), 'Six': $t(K + 'p_six', 'Six'),
    'Wicket': $t(K + 'p_wicket', 'Wicket'), 'Careful': $t(K + 'p_careful', 'Careful'), 'Normal': $t(K + 'p_normal', 'Normal'), 'Wild': $t(K + 'p_wild', 'Wild'),
    'You called it': $t(K + 'p_you_called_it', 'You called it'), 'Not this one': $t(K + 'p_not_this_one', 'Not this one'), 'Streak {n}': $t(K + 'p_streak_n', 'Streak {n}'),
    'best {n}': $t(K + 'p_best_n', 'best {n}'), 'What happens next?': $t(K + 'p_what_happens_next', 'What happens next?'), 'Bowling…': $t(K + 'p_bowling', 'Bowling…'), 'Bold': $t(K + 'p_bold', 'Bold'),
    'Calm': $t(K + 'p_calm', 'Calm'), '{n} questions waiting': $t(K + 'p_n_questions_waiting', '{n} questions waiting'),
    'Tap the question you will answer': $t(K + 'p_tap_the_question_you', 'Tap the question you will answer'),
    'Tap a question to push it up': $t(K + 'p_tap_a_question_to', 'Tap a question to push it up'),
  },
});
