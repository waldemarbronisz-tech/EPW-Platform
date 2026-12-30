// Panel preview: one screen full-window, drawn and framed as the panel
// draws it (no grid, no handles, the runtime frame or everything drawn
// fitted), and operable - a click on an apparatus is a COMMAND:
//   - with Studio's "Na żywo" on (liveValues present) it goes to the
//     controller (queued here, Studio drains the queue through
//     window.__synopticTakeCommands and POSTs /api/v1/commands), and the
//     symbol follows the controller's feedback like any live symbol;
//   - otherwise it operates the simulation (simulationSlice.operateAt),
//     exactly as the editor's own Podgląd does.
// Session state, never serialized, except mainScreenId - the screen the
// panel opens with (SPEC "Widok główny"), which is project data.

import type { StateCreator } from 'zustand';
import type { AppState } from './appState';
import type { SynopticObject } from './types';
import { deviceAsserted, tagAsserted } from './liveSlice';
import { DEFAULT_PULSE_MS } from '../symbols/scada/PushButtonSymbol';

export function isPushButton(obj: SynopticObject): boolean {
  return obj.type === 'scada.push_button';
}

/** The bit a push button writes (bindings.command.tag), or '' when none is set. */
export function pushButtonBit(obj: SynopticObject): string {
  return (obj.bindings?.command?.tag || '').trim();
}

/**
 * Etap E, "pięć płytek": the alarm actions a push button may carry
 * instead of a bit (bindings.command.action, on bindings.command.target -
 * a zone id or a line id of the project's Alarm department). The names
 * are the ADA Secure command names and the runtime's own
 * (shared/alarm_buttons.py) - the two lists must stay equal.
 */
export const ALARM_ACTIONS = [
  'ARM_FULL', 'ARM_NIGHT', 'DISARM', 'BYPASS_LINE', 'UNBYPASS_LINE',
  'WALK_TEST_START', 'WALK_TEST_STOP', 'SILENCE',
] as const;
export type AlarmAction = typeof ALARM_ACTIONS[number];

/** 'zone', 'line' or 'system': what the action's target names. */
export function alarmTargetKind(action: string): 'zone' | 'line' | 'system' | '' {
  if (['ARM_FULL', 'ARM_NIGHT', 'DISARM', 'WALK_TEST_START', 'WALK_TEST_STOP'].includes(action)) return 'zone';
  if (['BYPASS_LINE', 'UNBYPASS_LINE'].includes(action)) return 'line';
  if (action === 'SILENCE') return 'system';
  return '';
}

/** The alarm action of a push button (upper-cased), or '' for a bit button. */
export function alarmButtonAction(obj: SynopticObject): string {
  return (obj.bindings?.command?.action || '').trim().toUpperCase();
}

/** The zone or line the alarm button names, or ''. */
export function alarmButtonTarget(obj: SynopticObject): string {
  return (obj.bindings?.command?.target || '').trim();
}

/**
 * What one click of a push button sends: TOGGLE writes the opposite of
 * the bit's live value (an unreadable bit counts as FALSE, so the first
 * click sets it); PULSE writes TRUE and, `pulse_ms` later, FALSE - the
 * runtime page does exactly the same (page_synoptic.py). A button with
 * no bit sends nothing.
 */
export function pushButtonCommands(obj: SynopticObject, values: Record<string, unknown>): QueuedCommand[] {
  // An alarm button is the PANEL's: its click is a request to the alarm
  // system with a confirmation and a level check there. Studio
  // configures and watches, it does not arm or disarm - so the preview
  // relays nothing for it (shared/alarm_buttons.py, "Studio nie steruje").
  if (alarmButtonAction(obj)) return [];
  const bit = pushButtonBit(obj);
  if (!bit) return [];
  if (obj.editor?.button_mode === 'PULSE') {
    const pulse = Number(obj.editor?.pulse_ms) > 0 ? Number(obj.editor?.pulse_ms) : DEFAULT_PULSE_MS;
    return [{ bit, value: true }, { bit, value: false, delay_ms: pulse }];
  }
  return [{ bit, value: !(tagAsserted(values[bit]) ?? false) }];
}

export interface PanelPreviewState {
  /** The screen on show. */
  screenId: string;
  /** The screen that was being edited, to return to on exit. */
  returnScreenId: string;
  /** The editor's own preview mode before entering, to put back. */
  wasPreviewMode: boolean;
}

/** An apparatus command (POST /api/v1/commands) or a push button's bit write (POST /api/v1/bits/<bit>). */
export type QueuedCommand =
  | { deviceId: string; action: 'CLOSE' | 'OPEN' }
  | { bit: string; value: boolean; delay_ms?: number };

export type PreviewSlice = Pick<AppState,
  | 'panelPreview' | 'mainScreenId' | 'pendingCommands' | 'helpRequest'
  | 'enterPanelPreview' | 'exitPanelPreview' | 'setMainScreen' | 'commandAt' | 'takeCommands' | 'requestStudioHelp'
>;

export const createPreviewSlice: StateCreator<AppState, [], [], PreviewSlice> = (set, get) => ({
  panelPreview: null,
  mainScreenId: null,
  pendingCommands: [],
  helpRequest: { topicId: '', nonce: 0 },

  // Inside Studio (window.__EPW_STUDIO_EMBED__) F1 and Help do not open
  // this editor's own window: Studio's one help shows the topic, in
  // Studio's language. Studio reads this through __synopticStudioState.
  requestStudioHelp: (topicId) => set((state) => ({
    helpRequest: { topicId, nonce: state.helpRequest.nonce + 1 },
  })),

  enterPanelPreview: (screenId) => {
    const s = get();
    const known = (id: string | null | undefined) => !!id && s.screens.some(x => x.id === id);
    const target = known(screenId) ? screenId! : known(s.mainScreenId) ? s.mainScreenId! : s.activeScreenId;
    const already = s.panelPreview;
    if (target !== s.activeScreenId) s.switchScreen(target);
    set({
      panelPreview: already
        ? { ...already, screenId: target }
        : { screenId: target, returnScreenId: s.activeScreenId, wasPreviewMode: s.previewMode },
    });
    get().setPreviewMode(true);
  },

  exitPanelPreview: () => {
    const preview = get().panelPreview;
    if (!preview) return;
    set({ panelPreview: null, pendingCommands: [] });
    get().setPreviewMode(preview.wasPreviewMode);
    const s = get();
    if (preview.returnScreenId !== s.activeScreenId && s.screens.some(x => x.id === preview.returnScreenId)) {
      s.switchScreen(preview.returnScreenId);
    }
  },

  setMainScreen: (screenId) => set((state) => ({
    mainScreenId: screenId && state.screens.some(x => x.id === screenId) ? screenId : null,
    isDirty: true,
  })),

  commandAt: (objectId) => {
    const s = get();
    const obj = s.objects.find(o => o.id === objectId);
    if (obj && isPushButton(obj)) {
      const commands = pushButtonCommands(obj, s.liveValues || {});
      if (!commands.length) return null;
      set({ pendingCommands: [...s.pendingCommands, ...commands] });
      return commands[0];
    }
    const device = obj?.deviceId ? s.devices.find(d => d.id === obj.deviceId) : undefined;
    if (!device || device.behavior !== 'SWITCHED') return null;
    // The opposite of what the controller reports; an unreadable feedback
    // (no live value yet) is treated as open, so the first click closes.
    const asserted = deviceAsserted(device, s.liveValues || {});
    const command: QueuedCommand = { deviceId: device.id, action: asserted ? 'OPEN' : 'CLOSE' };
    set({ pendingCommands: [...s.pendingCommands, command] });
    return command;
  },

  takeCommands: () => {
    const queued = get().pendingCommands;
    if (queued.length) set({ pendingCommands: [] });
    return queued;
  },
});
