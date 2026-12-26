/** The free picture, video, sound and 3D parts LoopVib already has (owner, 27 Dec: use what we have, no cost, no extra set-up, full admin control). One list of the switches and
 *  the pages with their settings; it owns no setting. test/toolKit.test.ts. */
export type Tool = { name: string; where: string; keys: string[]; page: string; settings: string };
export const TOOLS: Tool[] = [
  { name: 'Effects', where: 'Glow, Hush, ads and the Shop', keys: ['effectsEngine'], page: 'effects', settings: 'Sides, groups, speed and strength: below on this page' },
  { name: 'Products that turn', where: 'Shop', keys: ['spinView'], page: 'madebypeople', settings: 'Check the photos of a store' },
  { name: '3D story', where: 'Story maker', keys: ['story3d', 'story3dInvite'], page: 'maker', settings: 'Designs and limits' },
  { name: '3D on VibeMap', where: 'VibeMap and Story maker', keys: ['travelCity3d', 'travelMap3d', 'travelMapVideo'], page: 'travel', settings: 'Which cities' },
  { name: '3D people', where: 'Profile photos in Glow and Hush', keys: ['avatarPeople', 'avatarMove'], page: 'userapp', settings: 'Limits for people' },
  { name: 'Beat maker', where: 'Glow', keys: ['beatMaker'], page: 'userapp', settings: 'Limits for people' },
  { name: 'Video on our server', where: 'Every video', keys: ['videoRender', 'studioJobs', 'videoColour'], page: 'maker', settings: 'What is on and how many a day' },
];
