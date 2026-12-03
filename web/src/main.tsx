import { AskWindow } from './Ask';
import { StrictMode } from 'react';
import { StepUpSheet } from './StepUp';
import { createRoot } from 'react-dom/client';
import './index.css';
import './motion/motions.css';
import App from './App';

createRoot(document.getElementById('root')!).render(<StrictMode><App /><StepUpSheet /><AskWindow /></StrictMode>);
