// Imported once, before any page (index.ts). Phones only: a browser has no such rule, and its list of parts can't be changed.
import { createElement } from 'react';
import { Platform } from 'react-native';
import { letTapsThrough } from './firstTap';
if (Platform.OS !== 'web') letTapsThrough(require('react-native'), createElement);      // require: the very object every page reads from
