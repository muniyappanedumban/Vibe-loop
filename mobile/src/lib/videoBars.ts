// Videos: are the buttons away now (videosClean, OFF)? The Videos page says so; the bottom bar and the chat button read it.
import { create } from 'zustand';
export const useVideoBars = create<{ hidden: boolean }>()(() => ({ hidden: false }));
export const hideBars = (hidden: boolean) => { if (useVideoBars.getState().hidden !== hidden) useVideoBars.setState({ hidden }); };
