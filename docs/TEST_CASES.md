# Test cases

The **Checked by** column names a test function in `tests/`, or says "Manual". `tests/test_docs.py` fails if a table names a test that doesn't exist. Run everything automatic with `pytest`.

## Starting and quitting

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| ST-01 | First run | Run `than` | Than appears and waves, and the background thread starts measuring | `test_start_samples_in_the_background_thread` |
| ST-02 | Run and quit for real | Open, wait a moment, quit | Exit code 0, no warnings, the session is marked clean | `test_main_runs_and_exits_cleanly` |
| ST-03 | Normal quit | Tray, Quit | Quits within 1 second and the background thread stops | `test_stop_is_fast_and_clean` |
| ST-04 | Quit right after opening | Open and quit at once | No hang, still a clean session | `test_stop_right_after_start` |
| ST-05 | Stop twice | Call stop twice in a row | The second call does nothing | `test_stop_twice` |
| ST-06 | Stop before starting | Call stop before start | No error, no session file | `test_stop_before_start` |
| ST-07 | Quit with windows open | Open the stats and the settings, then quit | Clean exit | `test_stop_with_panel_and_dialog_open` |
| ST-08 | Quit during a stuck measurement | A measurement takes 4 seconds, quit halfway | No crash, clean session | `test_quit_while_a_measurement_is_stuck` |
| ST-09 | Open a second copy | Than is running, open it again | The second one closes itself, the first carries on | `test_second_instance_exits_and_a_killed_one_does_not_block` |
| ST-10 | Cancelled shutdown | Windows asks to shut down and another app refuses | Than lives on with its tray icon | `test_cancelled_windows_shutdown_keeps_than_alive` |
| ST-11 | Data files can't be written | Block `than.log` or `than.lock` | Than still opens | `test_main_starts_when_data_files_cannot_be_written` |
| ST-12 | Start with Windows | Turn it on in Settings, sign out and in | Than opens by itself with no console window | Manual |
| ST-13 | Quit during the event log lookup | `wevtutil` takes 5 seconds, quit after 0.4 | It quits with a clean session | `test_quit_while_windows_log_is_being_read` |
| ST-14 | Lock of a dead process | Leave `than.lock` behind, open Than | Than opens as usual | `test_lock_of_a_dead_process_is_taken_over` |
| ST-15 | Lock from before the PC was renamed | Leave a `than.lock` with another PC name | Than still opens | `test_old_lock_from_before_the_computer_was_renamed` |
| ST-16 | Corrupt lock | `than.lock` full of zero bytes, open Than twice | Only one Than | `test_corrupt_lock_still_allows_only_one_than` |
| ST-17 | One part of the app fails | Make one feature raise an error | Than carries on and the error is in `than.log` | `test_an_error_in_one_part_does_not_stop_than` |

## Display and movement

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| DM-01 | Stand on the taskbar | Open the app | The feet touch the top of the taskbar | `test_feet_stand_on_the_work_area_bottom` |
| DM-02 | Bigger animation frames | Change the mood | The feet stay put | `test_bigger_frames_keep_the_feet_in_place` |
| DM-03 | Taskbar grows | Change the work area | Than is pushed up with it | `test_taskbar_growing_pushes_pet_up` |
| DM-04 | Unplug the second monitor | Than is standing on it | Than moves to the remaining screen | `test_unplugged_monitor_brings_pet_back` |
| DM-05 | No screens at all | The screen list is empty | Position kept, no error | `test_no_screen_at_all_keeps_position` |
| DM-06 | 150% scaling | Draw at 150% | Pixels stay crisp | `test_pixels_stay_crisp_at_150_percent` |
| DM-07 | Stroll | Leave the PC alone | Walks a bit, stops, reports its new position | `test_stroll_walks_then_reports_position` |
| DM-08 | Reach the edge | Stroll next to the screen edge | Turns around | `test_stroll_turns_at_the_edge` |
| DM-09 | Saved position is off screen | Open with a huge `pos_x` | Pulled back inside | `test_offscreen_position_is_clamped` |
| DM-10 | Bubble at the edge | Speak in a corner | The bubble stays fully on screen | `test_bubble_stays_on_screen_and_follows` |
| DM-11 | Two screens with different scaling | Drag Than back and forth | Right size and place on both | Manual |
| DM-12 | Default angle | Look at Than while idle | It faces straight at the user | `test_default_pose_faces_the_user` |
| DM-13 | Steps match movement | Stroll for a second | The window moves exactly as far as the feet step | `test_feet_do_not_slide_while_walking` |
| DM-14 | Turn into a side view | Start a stroll | The body turns smoothly instead of jumping | `test_body_turns_smoothly_into_a_side_view` |
| DM-15 | Turned picture matches the sprite | Compare both at angle 0 | Same shape and shading | `test_drawn_voxels_match_the_sprite` |
| DM-16 | Start a trick | Than stands | It moves into the trick and back out, without a jump | `test_than_moves_into_a_trick_and_back_out` |
| DM-17 | Change of mind | The mood changes back halfway | Than returns the same way | `test_a_change_of_mind_goes_back_the_same_way` |
| DM-18 | Dragged or hunting | Something sudden | No way in, it happens at once | `test_sudden_things_have_no_way_in` |

## Hunting

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| HU-01 | A whole hunt | Start with room to run | Sneak, chase, then catch or miss | `test_hunt_sneaks_chases_then_pounces` |
| HU-02 | No hunt | Walking off, in a game, busy, or no room | Than stays where it is | `test_hunt_refused` |
| HU-03 | Interrupted | Click, game, new mood, walking off, hide | The hunt stops at once | `test_hunt_can_be_interrupted` |
| HU-04 | Art for every critter | Load chicken, rabbit and crab at each level | All scenes exist and move | `test_every_hunt_scene_exists_and_moves` |
| HU-05 | Stay in place | Tick it in the menu | Only tricks on the spot, Than never moves | `test_stay_in_place_from_the_menu` |

## Mouse

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| MO-01 | Click | Click the body | Than gets petted | `test_click_pets` |
| MO-02 | Double-click | Double-click the body | The stats open with fresh numbers | `test_double_click_opens_panel_with_numbers` |
| MO-03 | Drag and drop | Hold, drag up, let go | Than hangs, falls, lands, then goes back to normal | `test_drag_fall_land_then_base` |
| MO-04 | Shaky click | Click while moving a few pixels | Still counts as a click | `test_small_hand_shake_is_still_a_click` |
| MO-05 | Drop past the edge | Drag off the screen and let go | Than comes back inside | `test_dropped_past_the_edge_comes_back_inside` |
| MO-06 | Lost release event | Another window takes the mouse | Than still falls | `test_lost_release_event_still_drops` |
| MO-07 | Right-click | Right-click the body | The menu opens at the cursor | `test_right_click_asks_for_menu_at_cursor` |
| MO-08 | Click a transparent area | Click beside the body | Than doesn't react | `test_transparent_pixels_ignore_clicks` |
| MO-09 | Turn with the wheel | Scroll over Than | It turns, then faces front again after a while | `test_wheel_turns_than_and_it_faces_front_again` |
| MO-10 | Turn by dragging | Drag sideways with the right button | It turns and the menu stays closed | `test_right_drag_turns_instead_of_opening_the_menu` |
| MO-11 | An act while Than is turned | Turn Than, then let it do a trick | It turns to the right angle for the act, then back to where you left it | `test_an_act_plays_at_its_own_angle_then_the_pose_returns` |
| MO-12 | Turn during an act | Scroll while it juggles | It goes back to the right angle within about a second | `test_turning_during_an_act_goes_back_soon` |

## Moods

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| MD-01 | Each reading passes its limit | Push each one past its limit | The right mood and animation | `test_each_trigger_gives_its_mood_and_animation` |
| MD-02 | Not hot for long enough | Past the limit for less than the hold time | No warning yet | `test_hold_time_boundary` |
| MD-03 | Hovering around the limit | Drop just below the entry limit | No flickering | `test_exit_threshold` |
| MD-04 | Several things at once | Trigger several conditions | Picked by priority | `test_priority_pairs` |
| MD-05 | Enter and leave a game | Turn full screen on, then off | Fades and lets clicks through, then back as before | `test_game_makes_pet_quiet_then_restores` |
| MD-06 | Hot or low battery in a game | Overheat while full screen | A warning shows, clicks still go through | `test_urgent_mood_in_game_stays_click_through` |
| MD-07 | Game while Than is hidden | Hide Than, enter and leave a game | Than stays hidden | `test_game_while_hidden_does_not_reveal_pet` |
| MD-08 | Idle tricks | PC is fine or charging | Plays a trick or strolls | `test_idle_tricks_when_healthy_or_charging` |
| MD-09 | No tricks at the wrong time | Game, sleep, full RAM, low battery | No tricks | `test_no_idle_tricks_in_other_moods` |
| MD-10 | PC wakes up | Two samples more than 60 seconds apart | Countdowns start over | `test_long_gap_restarts_hold` |
| MD-11 | Clock set back | The system time jumps back | Warnings still come on time | `test_backwards_clock_does_not_stall_the_hold` |
| MD-12 | A long day | Over 12 simulated hours | The right mood at each stage, no repeated lines | `test_a_long_day` |
| MD-13 | News is brief | Keep each condition for a minute | Shown for 8 seconds, then back to normal | `test_news_is_shown_briefly_then_back_to_normal` |
| MD-14 | Already charging at startup | Open Than while plugged in | No charging act | `test_already_plugged_in_at_startup_is_not_news` |
| MD-15 | Lasting problems | RAM stays full | Shown again after the cooldown | `test_lasting_problems_are_repeated_after_the_cooldown` |
| MD-16 | Every trick gets a turn | Draw 5000 tricks | All of them show up | `test_every_idle_animation_shows_up` |
| MD-17 | Tricks last long enough | Play a short loop | Whole loops for at least 8 seconds | `test_short_tricks_repeat_whole_loops_for_eight_seconds` |

## Lines

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| LN-01 | Speak only when the mood changes | Keep one condition for long | One line | `test_speaks_only_when_the_mood_changes` |
| LN-02 | Reminders | The condition comes back soon | Quiet until the cooldown ends | `test_say_cooldown_boundary` |
| LN-03 | Urgent news while hidden | Hide Than and overheat | A tray notification | `test_urgent_line_goes_to_tray_when_hidden` |
| LN-04 | Ordinary news while hidden | Hide Than and fill the RAM | Nothing | `test_ordinary_line_is_dropped_when_hidden` |
| LN-05 | Urgent news while visible | Low battery | A bubble and no extra tray message | `test_urgent_line_uses_bubble_when_visible` |
| LN-06 | Muted | Mute, then trigger each condition | Only overheating and low battery speak | `test_only_urgent_moods_interrupt_quiet` |
| LN-07 | Line length | Look at every line | Short, no odd characters | `test_line_is_short_and_clean` |

## Growing up

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| GR-01 | Unlock a form | Reach 10 hours together | Than evolves to level 2 and it is saved | `test_ten_hours_together_unlock_the_next_form` |
| GR-02 | Not visible right now | Reach the hours during a game | Than waits until the game ends | `test_growing_waits_until_the_user_can_see_it` |
| GR-03 | Time that does not count | Away from the PC, or overheating | No hours are added | `test_time_away_or_overheating_does_not_count` |
| GR-04 | Pick an older look | Choose Baby at level 3, restart | Baby is shown, also after a restart | `test_an_older_look_can_be_picked_and_kept` |
| GR-05 | Locked looks | Open Settings at level 2 | Adult is disabled and says when it unlocks | `test_only_unlocked_looks_can_be_picked` |
| GR-06 | Evolve with an older look on | Level 2 showing Baby, reach level 3 | The evolution plays from level 2, then Baby returns | `test_evolving_uses_the_real_level_then_returns_to_the_picked_look` |
| GR-07 | Broken growth file | Junk in `growth.json` | Starts over without an error | `test_broken_file_starts_over` |
| GR-08 | Hours are kept | Quit and reopen | The hours are still there | `test_growth_survives_a_restart` |

## Stats panel

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| PN-01 | All readings | Open the panel | Every row has a number and a state in words | `test_full_snapshot` |
| PN-02 | Missing sensors | No GPU, no battery | Says it's not available and hides the battery row | `test_missing_values_say_so_and_battery_disappears` |
| PN-03 | Open before the first sample | Double-click right after opening the app | The panel opens without errors | `test_open_panel_before_the_first_sample` |
| PN-04 | App list | Open the Apps tab, wait, close | Refreshes while open, stops when closed | `test_panel_refreshes_processes_only_while_open` |
| PN-05 | Sort by CPU | Press CPU | The new list is sorted by CPU | `test_sort_button_asks_for_cpu` |
| PN-06 | Change limits | Lower the RAM limit with the panel open | The words follow the new limit | `test_panel_uses_new_thresholds` |
| PN-07 | Click outside | The panel loses focus | The panel closes | `test_closes_when_it_loses_focus` |
| PN-08 | HTML in an app name | A process named `<b>x</b>` | Shown as is | `test_names_are_never_html` |
| PN-09 | Closed panel | New readings arrive after closing | The window isn't touched | `test_a_closed_panel_is_left_alone` |
| PN-10 | Tabs | Switch between Overview, Claude and Apps | The panel keeps its place and size | `test_tabs_keep_the_panel_in_place` |
| PN-11 | No Claude numbers yet | Open the Claude tab | It says what to turn on or do | `test_claude_tab_says_how_to_get_numbers` |
| PN-12 | Every look and layout | Open each tab in all 31 combinations, as a baby and as an adult | No word or button is cut off | `test_nothing_is_cut_off_in_any_look` |
| PN-13 | Change the look while open | Pick another look on the Apps tab | The numbers, the tab and the window stay | `test_a_new_look_keeps_everything_in_place` |
| PN-14 | Next look | Click Than in the panel | The next look; after the last comes the plain one | `test_a_click_on_than_asks_for_the_next_look` |
| PN-15 | Look menu | Press Look | All looks and layouts, with a tick at the current ones | `test_the_menu_offers_every_look_and_layout` |
| PN-16 | Layout for the plain look | Pick a layout while the plain look is on | Meadow in that layout, since the plain look has just one | `test_choosing_a_layout_leaves_the_plain_look` |
| PN-17 | No battery | Open Overview on a desktop PC | The tiles close the gap | `test_tiles_leave_no_hole_without_a_battery` |
| PN-18 | The look is remembered | Choose a look, then save Settings | The look stays | `test_the_look_of_the_panel_is_remembered` |
| PN-19 | Closed panel costs nothing | Close the panel | Than in it stops moving | `test_than_rests_while_the_panel_is_closed` |

## Settings

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| SE-01 | Save and reopen | Change settings, restart | They're kept | `test_config_is_kept_between_runs` |
| SE-02 | Cancel | Edit, then Cancel or Esc | Nothing changes | `test_cancel_and_escape_discard` |
| SE-03 | Apply at once | Change size and interval, Save | Than resizes and the monitor changes pace | `test_dialog_changes_reach_pet_and_worker` |
| SE-04 | Mute from the tray with the dialog open | Mute, then Save | Mute and position aren't overwritten | `test_mute_from_tray_survives_open_dialog` |
| SE-05 | Open settings twice | Choose Settings while it's open | Only one dialog | `test_only_one_dialog_and_it_can_reopen` |
| SE-06 | Corrupt settings file | Empty, all zeros, wrong types | Defaults are used | `test_corrupt_config_starts_with_defaults` |
| SE-07 | Absurd position in the file | `pos_x` beyond 32 bits | Than still opens | `test_absurd_position_in_config` |
| SE-08 | Power cut while saving | Check the write order | Data reaches the disk before the old file is replaced | `test_config_is_flushed_before_replacing` |
| SE-09 | Start with Windows fails | The registry refuses | Settings don't claim it's on | `test_autostart_failure_is_not_saved` |
| SE-10 | Settings lost while starting with Windows | Delete `config.json`, open Settings, Save | The box shows the truth, or the Run key is removed | `test_autostart_can_be_turned_off_after_config_is_lost` |
| SE-11 | Dark mode | The computer uses dark mode | Check boxes are visible, ticked or not | `test_check_boxes_show_in_dark_mode` |

## Tray

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| TR-01 | Hide and show | Hide Than, then Show Than | Than follows, and so does the menu text | `test_hide_and_show_from_tray` |
| TR-02 | Quit | Choose Quit | Calls Qt's quit | `test_quit_from_tray_reaches_qt` |
| TR-03 | Left-click | Left-click the icon | Opens the panel; a right-click doesn't | `test_only_left_click_opens_panel` |
| TR-04 | Mute | Choose Do not disturb | The tick is right and signals don't loop | `test_app_can_echo_mute_back_without_looping` |
| TR-05 | Icon | Look at every size | Than's head is visible | `test_icon_has_the_dragon_at_every_size` |
| TR-06 | Explorer restarts | Restart Windows Explorer in Task Manager | The icon returns and Than stays above the taskbar | Manual |

## History

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| HI-01 | Samples and heartbeat | 120 simulated seconds | All samples there, heartbeat updated | `test_worker_records_and_beats` |
| HI-02 | Delete old samples | 3 simulated days | Cleaned up once a day | `test_worker_prunes_once_a_day` |
| HI-03 | Data survives a restart | Quit and read the file | Old samples are still there | `test_history_survives_a_restart` |
| HI-04 | Corrupt history file | Put junk in `history.db` | Set aside, and a new file is made | `test_corrupt_file_is_set_aside` |
| HI-05 | Corruption while running | The file breaks while in use | Recreated, and recording goes on | `test_corruption_while_running_starts_over` |
| HI-06 | Folder can't be written | Put a file where the folder should be | Than runs without history | `test_read_only_data_folder` |
| HI-07 | File from an older version | Open it with this version | The new columns are added, old samples stay | `test_a_file_from_an_older_version_gets_the_new_columns` |
| HI-08 | Heaviest app | Use the PC for a while | Noted every 5 minutes, not in games or while away | `test_heaviest_app_is_noted_every_five_minutes` |

## Sudden shutdowns

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| CR-01 | The PC crashed last time | Old session not clean, PC rebooted | Than is dizzy and says a line until petted | `test_crash_is_shown_until_petted` |
| CR-02 | See when it happened | Open the panel | The time is there; closing it cures Than | `test_crash_time_is_shown_when_panel_opens` |
| CR-03 | The time doesn't vanish | Keep the panel open past a sample | The time is still there | `test_crash_time_stays_while_panel_is_open` |
| CR-04 | Crash while muted | Open the panel, then unmute | The user still gets told | `test_unseen_crash_is_not_lost_while_muted` |
| CR-05 | Only the app was killed | End Than in Task Manager, reopen | Not dizzy, just a crash log entry | `test_app_only_crash_is_ignored` |
| CR-06 | Windows says it was normal | No abnormal event in the log | No report | `test_event_log_answer` |
| CR-07 | Clock drift | Boot time is off by a few seconds | Not mistaken for a reboot | `test_clock_drift_is_not_a_reboot` |
| CR-08 | A real power cut | See the list to try by hand | The right time, within 1 minute | Manual |
| CR-09 | Cancelled shutdown, then a real power cut | Mark clean, run 11 more seconds, crash | The next run still reports it | `test_power_loss_after_a_cancelled_shutdown_is_noticed` |

## Crash log

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| LG-01 | The PC crashes | Unfinished session with samples before it | Time, last temperature and 10-minute peak are saved | `test_machine_crash_is_saved_with_the_state_before_it` |
| LG-02 | Than crashes | Cause a low-level crash and reopen | One entry with the traceback | `test_app_crash_is_saved_with_its_error` |
| LG-03 | Quit soon after a PC crash | Quit while Windows is still being asked | The next start still records it | `test_crash_is_recorded_even_if_the_user_quits_early` |
| LG-04 | No samples at all | Empty history | The time is still saved | `test_incident_without_any_history` |
| LG-05 | Many crashes | Add more than the limit | Newest first, oldest dropped | `test_round_trip_newest_first_and_capped` |
| LG-06 | Bad lines in the file | Insert a line that isn't JSON | Skipped, others kept | `test_bad_lines_are_skipped` |
| LG-07 | Can't be written | The folder is blocked | Than carries on | `test_unwritable_folder_does_not_raise` |
| LG-08 | View the log | Open it with and without entries | Rows, or a message saying it's empty | `test_dialog_shows_rows_or_an_empty_message` |
| LG-09 | Open the log repeatedly | Choose Crash log three times | Only one window | `test_only_one_incidents_window` |
| LG-10 | An error on every tick | The same error many times | Logged only a few times | `test_repeated_error_does_not_flood_the_log` |
| LG-11 | A real crash on Windows | See the list to try by hand | The right kind of entry | Manual |
| LG-12 | The 10 minutes before | The PC cuts out | The entry keeps them and draws a chart | `test_the_last_ten_minutes_are_kept_with_the_crash` |
| LG-13 | Screen unplugged just before | Unplug a screen, then cut the power | The entry says so | `test_a_screen_unplugged_just_before_is_mentioned` |
| LG-14 | Entries from older versions | Open the log | They still show, without a chart | `test_old_entries_without_a_trail_still_open` |

## Weekly report

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| WK-01 | Hours per day | Turn the PC on and off | Time it was off isn't counted | `test_hours_per_day_skip_the_time_it_was_off` |
| WK-02 | Overheating | Get hot twice, with a short break in one | Two spells, and the highest temperature | `test_heat_is_counted_in_spells` |
| WK-03 | Open the report | Menu, **Weekly report** | One window with the last 7 days | `test_weekly_report_opens_from_the_menu` |
| WK-04 | A new week begins | Keep Than open | Than mentions the report once | `test_a_new_week_is_mentioned_once` |
| WK-05 | No data yet | Open it on the first day | It says so | `test_an_empty_week` |

## Care and reminders

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| CA-01 | Healthy hours | Use the PC without trouble | 1 point an hour, none while away | `test_one_point_for_each_healthy_hour` |
| CA-02 | Fixing trouble | Cool down, free RAM or disk, or plug in | 3 points | `test_fixing_trouble_pays` |
| CA-03 | Farming points | Cause the same trouble again and again | Paid once an hour | `test_trouble_pays_once_an_hour_and_not_for_spikes` |
| CA-04 | Feed Than | Choose a snack in the menu | Points go down, Than eats and grows a little | `test_feeding_uses_points_and_helps_growth` |
| CA-05 | Collection | Open it with one trick seen | Others are only shapes; a click plays a seen one | `test_collection_window_hides_what_is_new` |
| CA-06 | Water | Work for the set time | Than drinks and says so; a break restarts the count | `test_water_after_an_hour_of_work` |
| CA-07 | Water during a game | The time is up in full screen | Than waits until the game is over | `test_water_reminder_waits_for_the_game_to_end` |
| CA-08 | Bedtime | Be at the PC at that time | Mentioned once a night, also after midnight | `test_bedtime_is_mentioned_once_a_night` |
| CA-09 | Reminders off | Change nothing | No reminders | `test_reminders_are_off_by_default` |

## Expenses

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| EX-01 | Type an expense | `cafe 35k`, `điện 1tr2`, `pho 45.000` | Right note, amount and category | `test_understands` |
| EX-02 | Not an expense | No number, or nonsense | Nothing is saved | `test_not_an_expense` |
| EX-03 | The box above Than | Type and press Enter | Saved; without an amount the box stays open | `test_box_previews_and_saves_on_enter` |
| EX-04 | The month | Open **Expenses** | Total, categories, every entry; Delete removes one | `test_month_window` |
| EX-05 | Save as CSV | A note with accents or starting with = | Accents stay, formulas don't run | `test_csv_keeps_accents_and_defuses_formulas` |
| EX-06 | Shortcut already taken | Another app uses Ctrl+Alt+M | Than says so and switches it off | `test_taken_shortcut_switches_itself_off` |
| EX-07 | Shortcut | Press it in another app on Windows | The box opens | `test_windows_reports_the_shortcut` |

## Phone link

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| PH-01 | Off by default | Open Than | No port is open | `test_phone_link_is_off_until_turned_on` |
| PH-02 | A paired phone asks | Scan the code, open the app | It gets the numbers | `test_a_paired_phone_gets_an_answer` |
| PH-03 | A stranger asks | Connect without the key | No answer, connection closed | `test_strangers_get_silence` |
| PH-04 | From the internet | An address outside private networks | Refused | `test_only_the_local_network` |
| PH-05 | Claude is done | The phone is waiting | It hears at once, and only once | `test_news_arrives_at_once_and_only_once` |
| PH-06 | During a game | Claude finishes in full screen | Than keeps quiet on the PC, the phone hears it | `test_phone_hears_about_claude_even_during_a_game` |
| PH-07 | The PC gets a new address | The phone searches the network | The PC answers its own phone | `test_the_phone_finds_a_pc_that_moved` |
| PH-08 | Unpair | Press **Unpair all phones** | Old phones get nothing | `test_unpairing_locks_old_phones_out` |
| PH-09 | What is shared | Look at the message | Numbers and moods, nothing personal | `test_status_has_numbers_and_nothing_personal` |
| PH-10 | Same language on both sides | The shared example file | Python and Kotlin read it alike | `test_shared_example_with_the_android_app` |

## Android app

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| AN-01 | Same language as the PC | Read the shared example | Every field arrives, and a changed byte or wrong key is refused | `readsWhatThePcWrote` |
| AN-02 | Someone else's code | Scan another QR code | Refused | `refusesOtherLinks` |
| AN-03 | An address on the internet | A link with a public address | It is never contacted | `staysOnPrivateNetworks` |
| AN-04 | Ask the PC | Pair and open the app | The PC's numbers | `asksThePc` |
| AN-05 | The PC has a new address | Ask at the old one | The phone finds it again | `comesBackToAPcThatMoved` |
| AN-06 | A window has ended | The 5 hours are over | No percentage until the PC knows the new one | `understandsTheStatus` |
| AN-07 | The phone is in trouble | Hot, low, warm or full | The most pressing mood wins | `moodFollowsThePhone`, `claudeComesAfterTrouble` |
| AN-08 | Widgets | Every look in four sizes, paired and alone | All numbers fit | `everyDesignDrawsInEverySize` |
| AN-09 | Weight of a widget | Every look with Than's four pictures | Light enough for the home screen, and the list is long enough to scroll | `widgetsAreNotTooHeavy` |
| AN-10 | Change the look | Tap Than on one widget, then choose a look in the app | First only that widget changes, then all | `widgetsRememberTheirOwnLook` |
| AN-11 | Turn news and walking on and off | Use both switches | One notification, and none left behind | `listensAndWalksInTheBackground` |
| AN-12 | Than out on the screen | Four hours with eight different kinds of luck | Everything happens, and never outside the screen | `walksFliesAndStaysOnTheScreen` |
| AN-13 | In the air and on the floor | Watch which animation plays where | Flying ones only in the air, ground ones only on the floor | `theRightKindOfAnimationInTheRightPlace` |
| AN-14 | Flying | Watch for eight hours | Less than a sixth of the time in the air is spent moving | `hardlyMovesWhileFlying` |
| AN-15 | Starting something new | Than is still turning | It doesn't move yet | `waitsUntilThePictureIsReady` |
| AN-16 | Pick Than up | Drag it a little and let go | It hangs, falls and lands | `canBeCarriedAndFallsDown` |
| AN-17 | Pick Than up and lift it high | Let go | It spreads its wings and stays there | `spreadsItsWingsWhenLetGoHighUp` |
| AN-18 | Claude works | Than is out | It stays and forges iron, on a cloud if it's flying | `staysPutWhileClaudeWorks` |
| AN-19 | Landscape, widget on the home screen, restart | `tools/android_check.sh` | Than makes room, the widget scrolls and changes its look, all comes back | Manual |
| AN-20 | A Samsung phone | Install, pair, lock the phone, let Claude finish | The news arrives while locked | Manual |
| AN-21 | Smooth changes | Start an animation that isn't loaded | The screen never waits for it | `changingAnimationsNeverHoldsUpTheScreen` |
| AN-22 | Stay in one place | Turn it on while Than flies | It hovers there and does tricks, until turned off | `staysInOnePlace` |
| AN-23 | Lock screen widget | Both sizes, paired, alone and with old numbers | White on nothing, with words for TalkBack | `theLockScreenWidgetIsWhiteInBothSizes` |
| AN-24 | Only for Samsung | Look at what the phone may offer | Only the category of Samsung's lock screen | `onlySamsungsLockScreenIsOfferedTheLockWidget` |
| AN-25 | On a real Samsung | On One UI 8 and on 9: hold the lock screen, tap the widgets, add both sizes, change the clock's colour | Than is listed, fits, and changes colour too | Manual |

## Claude Code

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| CL-01 | Link | No `settings.json` yet | Hooks and status line are added | `test_connect_creates_settings` |
| CL-02 | Link twice | Link when already linked | Only one set | `test_connect_twice_keeps_one_copy` |
| CL-03 | Unlink | Link, then unlink, with other hooks present | Exactly as before | `test_disconnect_restores_exactly_what_was_there` |
| CL-04 | Own status line | Link with a `statusLine` present | Left alone, and the user is told limits aren't available | `test_existing_status_line_is_never_replaced` |
| CL-05 | Odd status line | `statusLine` is a string, number or list | Kept as is | `test_status_line_of_unknown_shape_is_kept` |
| CL-06 | Odd hooks | Hook groups with a wrong shape | Each entry is kept | `test_handlers_of_unknown_shape_are_kept` |
| CL-07 | Corrupt file or comments | Bad JSON, `//` lines | Not edited, and the user is told | `test_strange_settings_are_left_untouched` |
| CL-08 | Other encodings | UTF-16, odd bytes, empty file | Not a byte changes | `test_unreadable_bytes_are_never_rewritten` |
| CL-09 | BOM, accents, big numbers | Link, then unlink | The content is intact | `test_bom_accents_and_big_numbers_survive` |
| CL-10 | Half an emoji | A lone `\ud83d` in the file | No error | `test_half_an_emoji_in_settings` |
| CL-11 | Backup | Link for the first time | A `.than-backup` file exists | `test_a_backup_is_kept` |
| CL-12 | Claude Code writes at the same time | The file changes during the hook test | That change is kept | `test_edit_made_while_the_hook_is_being_checked_is_kept` |
| CL-13 | Power cut while writing | Check the write order | Data reaches the disk before the old file is replaced | `test_settings_are_flushed_before_replacing` |
| CL-14 | Can't be written | The file is locked | An error is shown, the old file is intact | `test_write_failure_is_reported` |
| CL-15 | Relink after Python moved | Link with the old path, then the new one | Only the new path is left | `test_reconnecting_replaces_a_moved_python` |
| CL-16 | Python moved, Than reopens | The hooks point to a missing path | Than repairs them | `test_moved_python_is_repaired_on_start` |
| CL-17 | `config.json` lost while linked | Open Settings, Save | The box shows the truth, or the hooks are removed | `test_claude_can_be_unlinked_after_config_is_lost` |
| CL-18 | Spaces in the path | Python in a folder with spaces | The short 8.3 name is used | `test_status_command_suits_bash_and_powershell` |
| CL-19 | Odd hook input | Text that isn't JSON | Exit code 0, Claude isn't blocked | `test_hook_never_fails` |
| CL-20 | Privacy | The hook receives chat text too | Only event type, session id and time are kept | `test_hook_translates_events_and_keeps_nothing_else` |
| CL-21 | Working, waiting, done | Send the three events in turn | Three matching animations, with lines | `test_claude_working_waiting_and_done` |
| CL-22 | A very long turn | Claude works for 40 minutes | It's announced | `test_a_very_long_turn_is_announced` |
| CL-23 | Muted or in a game | Claude needs an answer | Than stays quiet | `test_claude_is_silent_when_the_user_wants_quiet` |
| CL-24 | Weekly limit | 82% used | The panel shows it with the reset day, and Than mentions it once | `test_weekly_usage_reaches_the_panel_and_warns` |
| CL-25 | Passing a mark while muted | Unmute, then new numbers arrive | Only now does Than mention it | `test_weekly_warning_waits_until_than_may_speak` |
| CL-26 | Last week's numbers | Open Than after the reset | No warning | `test_no_warning_for_a_week_that_is_over` |
| CL-27 | Than isn't running | The hooks send lots of mail | The number of files is capped | `test_inbox_does_not_grow_when_than_is_closed` |
| CL-28 | Real use with Claude Code | See the list to try by hand | Hooks and status line work on Windows | Manual |
| CL-29 | The app's chat reports | Claude calls `notify` | One piece of mail, and no chat text | `test_notify_posts_mail` |
| CL-30 | A bad call | Unknown or missing status | An error, nothing posted | `test_bad_call_posts_nothing` |
| CL-31 | Done without a start | A chat reports done | It's announced | `test_a_report_is_announced_without_a_start` |
| CL-32 | The server as a process | Junk, then a call | It answers and carries on | `test_server_as_a_real_process` |
| CL-33 | Link and unlink with the app | Its config has preferences | The server is added, then removed, the rest intact | `test_link_adds_the_server_and_unlink_removes_it` |
| CL-34 | Odd or foreign app config | Bad JSON, or another server called `than` | Not a byte changes | `test_odd_or_foreign_app_config_is_left_alone` |
| CL-35 | Linked before this version | Than reopens | The server is added | `test_an_older_link_gets_the_server` |
| CL-36 | Real use with the Claude app | See the list to try by hand | Than announces chat replies | Manual |
| CL-37 | Only the Claude app | No Claude Code on the PC | Linking still works | `test_the_app_alone_can_be_linked` |
| CL-38 | Synara, terminal or app | One reply logged several times, resumed or by a subagent | Counted once | `test_claude_replies_are_counted_once` |
| CL-39 | Today and 7 days | Replies from 10 days | Only the right days count | `test_today_and_seven_days` |
| CL-40 | Midnight | Keep Than open into the next day | Today starts at 0 | `test_a_new_day_starts_at_zero` |
| CL-41 | Long logs | Count again after a new reply | Only the new line is read | `test_only_new_lines_are_read` |
| CL-42 | Weeks of logs | Reading runs out of time | It carries on at the next turn | `test_a_slow_read_continues_next_time` |
| CL-43 | Damaged logs | Odd bytes, wrong types | Skipped, the rest is counted | `test_broken_logs_do_no_harm` |
| CL-44 | Neither tool installed | No log folders | The panel says so | `test_no_logs_at_all` |
| CL-45 | Codex | The same summary twice | Counted once | `test_codex_summaries_are_counted_once` |
| CL-46 | Newer Codex | Requests and summaries in one turn | No double counting | `test_codex_requests_replace_summaries` |
| CL-47 | Codex fork | A session starts with its parent's history | The copy is skipped | `test_codex_forks_skip_the_copied_start` |
| CL-48 | Codex archive | A session moves to the archive | No double counting | `test_codex_archived_sessions_are_not_counted_twice` |
| CL-49 | Codex limits | Several logs with percentages | The newest is shown | `test_codex_limits_come_from_the_newest_log` |
| CL-50 | Token privacy | Logs hold chats and paths | Only numbers are kept, nothing is written | `test_only_numbers_are_kept` |
| CL-51 | Token count off | Leave **Count tokens** unticked | Logs are never opened | `test_worker_counts_only_when_asked` |
| CL-52 | Tokens on the panel | Turn it on, with Codex installed but not in use | Tokens show, without a Codex row | `test_panel_shows_tokens_only_when_on` |
| CL-53 | Session tokens | Replies across several hours | Only the running 5 hours count | `test_session_is_the_running_five_hours` |
| CL-54 | A trick while Claude works or waits | Claude starts during a trick | The trick stops, and no new one starts until Claude is done | `test_no_playing_while_claude_is_busy` |
| CL-55 | A trick over the done sign | A trick is due while the sign is up | The sign stays | `test_the_done_sign_is_not_replaced_by_a_trick` |
| CL-56 | Limits without a terminal | Open the Claude tab while linked | Than runs `claude -p /usage` and shows both percentages | `test_limits_are_asked_for_when_the_claude_tab_opens` |
| CL-57 | What Claude Code is told | Ask for the limits | Only `/usage`: no tools, hooks, MCP servers or saved session | `test_claude_code_is_run_with_nothing_but_the_question` |
| CL-58 | Limits during a game or a nap | Full screen, or nobody there | No program is started | `test_limits_are_not_asked_for_during_a_game_or_a_nap` |
| CL-59 | Limits without the link | **Link with Claude** is off | Claude Code is never started | `test_limits_are_not_asked_for_without_the_link` |
| CL-60 | No limits | Claude Code missing, too old or signed out | The Claude tab says what to do | `test_no_limits` |
| CL-61 | Claude Code outside PATH | Than opened from Finder | It's found in the usual folders | `test_claude_is_found_outside_the_path` |
| CL-62 | Claude Code only inside VS Code or the Claude app | No `claude` command | The newest copy is used | `test_the_newest_copy_in_an_editor_or_the_app_is_found` |

## Performance

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| PF-01 | No wasted drawing | Count repaints | Only when the frame changes | `test_repaints_only_when_the_frame_changes` |
| PF-02 | Hidden means resting | Hide Than | The animation timer stops | `test_timer_runs_only_while_visible` |
| PF-03 | Pictures in RAM are capped | Play many animations | At most 6 are kept | `test_lru_drops_the_least_recently_used` |
| PF-04 | Stopped means stopped | Quit and wait | No more samples | `test_no_sampling_after_stop` |
| PF-05 | Battery: let the discrete GPU sleep | Unplug | NVML isn't called | `test_battery_never_touches_nvml` |
| PF-06 | Three days running | Note RAM and CPU in Task Manager each day | RAM doesn't creep up, CPU averages under 1% | Manual |

## Privacy and compatibility

| ID | Situation | Steps | Expected | Checked by |
|---|---|---|---|---|
| PR-01 | No network, key logging or screenshots | Scan the source | No such calls; the Claude usage page opens in the browser | `test_no_network_hooks_or_screenshots` |
| PR-02 | No hidden imports | Scan the source | No dynamic imports | `test_no_hidden_imports` |
| PR-03 | Running other programs | Scan the source | Only `session.py` calls `wevtutil`, and `connect.py` tests Than's own hook | `test_only_three_modules_run_programs` |
| PR-04 | Missing Win32 functions | Run off Windows or on an old version | Safe values | `test_missing_function_is_safe` |
| PR-05 | No NVIDIA card | Driver missing | The panel says so, and it retries later | `test_no_driver_retries_once_per_interval` |
| PR-06 | No connections | Watch Than in Resource Monitor, Network tab | No connections | Manual |

## To try by hand on Windows

Automated tests have no real screen, so nothing below has been checked by them. Save your work before trying the sudden shutdowns.

**Window and mouse**

- [ ] Click the empty space around Than: the window behind gets the click.
- [ ] Type in Word or Notepad while Than talks, strolls and changes mood: the text cursor stays.
- [ ] Than has no taskbar button and isn't in Alt+Tab.
- [ ] Click outside the stats panel: it closes, also when opened from the tray.
- [ ] Press **Look** in the panel: the menu opens, the panel stays, and the choice shows at once.

**Taskbar and screens**

- [ ] Taskbar on auto-hide or on another edge: Than stands in the right place.
- [ ] Plug and unplug HDMI while Than is on that screen; switch between one screen and extended.
- [ ] Screens at 100% and 150%: drag across, no blur and no jumping.

**Games**

- [ ] Exclusive and borderless full screen: Than fades, clicks go through, the game isn't minimised.
- [ ] Set a low heat limit and enter a game: Than warns without the game losing the mouse.
- [ ] Open each game that has anti-cheat with Than running: matches start normally, no warnings.
- [ ] FPS with and without Than is about the same.

**GPU and battery**

- [ ] GPU temperature and load match Task Manager in a game.
- [ ] Unplug: after a few minutes the discrete GPU really sleeps. Plug in: the readings return.
- [ ] Update the NVIDIA driver while Than runs: no crash, readings return within about a minute.

**Sleep, shutdown, power cuts**

- [ ] Sleep and hibernate for a few hours: Than carries on and reports no crash.
- [ ] Shut down with Fast Startup on and off, and restart: no crash reported next time.
- [ ] Shut down with unsaved text in Notepad, then Cancel: Than still runs and is in the tray.
- [ ] Hold the power button until the PC is off: next time Than gives the right time, and `config.json` and `history.db` are intact.

**Install and startup**

- [ ] Double-click `install.bat` with and without Python: shortcuts appear, Than opens, no console window stays.
- [ ] Run `install.bat` again with Than open: it asks you to quit Than, then updates and keeps the settings.
- [ ] Double-click `uninstall.bat`: shortcuts, program folder, startup entry and Claude Code hooks are gone.
- [ ] Turn on "Start with Windows" and restart: Than opens without a console flash. Turn it off and it doesn't.
- [ ] A Windows user name with spaces and accents: the app opens and saves its settings.

**Crash log**

- [ ] End Than in Task Manager and reopen: there's a "Than stopped unexpectedly" entry and Than isn't dizzy.
- [ ] Sign out while another app takes over 10 seconds to close: no new entry next time.
- [ ] After a real power cut: "The PC cut out" has a sensible time and temperature, and the folder button works.

**Phone**

- [ ] Windows: turn sharing on. The firewall asks once, and after allowing private networks the phone connects.
- [ ] Scan the code with the app's scanner and with the camera app.
- [ ] Samsung: every look, small and wide, also after resizing.
- [ ] Samsung: Than takes off, hovers and lands smoothly, and the buttons beside it still work.
- [ ] Samsung: news arrives with the screen locked for an hour.
- [ ] Turn the PC off: the phone says it's out of reach, and reconnects by itself later.

**Claude Code**

Back up `%USERPROFILE%\.claude\settings.json` first.

- [ ] With Git Bash: send a request longer than 20 seconds. Than forges iron, then announces it's done, and the status line shows "Than".
- [ ] Without Git Bash (Claude Code uses PowerShell): the same.
- [ ] No console flash when sending, finishing or updating the status line.
- [ ] Python in a folder with spaces and accents: the status line still works in both shells.
- [ ] Claude asks for permission: Than waves, and stops after you answer.
- [ ] Pro plan or higher: the weekly percentage matches `/usage` in Claude Code.
- [ ] Sign in to Claude Code with a Pro plan or higher and open the Claude tab: the percentages match `/usage` within a few seconds.
- [ ] Close a session with `/exit` and with the terminal's X: Than doesn't forge forever.
- [ ] Untick the link: `settings.json` matches the backup and new Claude sessions show no hook errors.
- [ ] Claude app: link, quit the app completely and reopen it. Ask for a long task in a chat, allow the tool, and Than announces it's done.
- [ ] Claude app, Code tab: a finished task is announced once, not twice.
- [ ] Untick the link and reopen the app: the `than` tool is gone.
- [ ] Tick **Count tokens** and send a message in Claude Code, Codex or an app that runs them: today's number grows within about 15 seconds.
