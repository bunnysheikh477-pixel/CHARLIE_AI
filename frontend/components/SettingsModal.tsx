"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import { api } from "@/lib/api";
import type {
  CallSettings,
  Contact,
  HistoryFormatSettings,
  HistoryStatus,
  PcDirectory,
  PcFileEntry,
  PcProcess,
  PcStatus,
  PcSystemInfo,
  Profile,
  SystemCommand,
  WebCommand,
} from "@/lib/types";

export type MainTab =
  | "personal"
  | "commands"
  | "phonebook"
  | "calls"
  | "history"
  | "pc";
type PersonalTab = "profile" | "edit";
type CommandTab = "system" | "web";
type ContactTab = "list" | "add";

interface SettingsModalProps {
  open: boolean;
  onClose: () => void;
  notify: (kind: "success" | "error", message: string) => void;
  privacyMode: boolean;
  initialTab?: MainTab;
}

const EMPTY_PROFILE: Profile = {
  name: "",
  designation: "",
  mobile: "",
  email: "",
  city: "",
};

const EMPTY_CALL_SETTINGS: CallSettings = {
  provider: "phone_link",
  country_code: "+92",
  message: "Hello from Wanda. This is an automated assistant call.",
  twilio_sid: "",
  twilio_token: "",
  twilio_from: "",
  twilio_configured: false,
};

const DEFAULT_FORMAT_SETTINGS: HistoryFormatSettings = {
  mode: "off",
  lastRun: "",
  lastWeek: "",
};

export default function SettingsModal({
  open,
  onClose,
  notify,
  privacyMode,
  initialTab = "personal",
}: SettingsModalProps) {
  const [tab, setTab] = useState<MainTab>(initialTab);
  const [personalTab, setPersonalTab] = useState<PersonalTab>("profile");
  const [commandTab, setCommandTab] = useState<CommandTab>("system");
  const [contactTab, setContactTab] = useState<ContactTab>("list");

  const [loading, setLoading] = useState(false);
  const [profile, setProfile] = useState<Profile>(EMPTY_PROFILE);
  const [profileDraft, setProfileDraft] = useState<Profile>(EMPTY_PROFILE);
  const [savingProfile, setSavingProfile] = useState(false);

  const [history, setHistory] = useState<HistoryStatus | null>(null);

  const [contacts, setContacts] = useState<Contact[]>([]);
  const [newContact, setNewContact] = useState({ name: "", phone: "" });

  const [systemCommands, setSystemCommands] = useState<SystemCommand[]>([]);
  const [newSystem, setNewSystem] = useState({ name: "", path: "" });

  const [webCommands, setWebCommands] = useState<WebCommand[]>([]);
  const [newWeb, setNewWeb] = useState({ name: "", url: "" });

  const [callSettings, setCallSettings] = useState<CallSettings>(EMPTY_CALL_SETTINGS);
  const [callDraft, setCallDraft] = useState<CallSettings>(EMPTY_CALL_SETTINGS);
  const [callTarget, setCallTarget] = useState("");
  const [savingCalls, setSavingCalls] = useState(false);
  const [calling, setCalling] = useState(false);

  const [formatSettings, setFormatSettings] = useState<HistoryFormatSettings>(
    DEFAULT_FORMAT_SETTINGS,
  );
  const [formatting, setFormatting] = useState(false);

  const [pcStatus, setPcStatus] = useState<PcStatus | null>(null);
  const [pcSystem, setPcSystem] = useState<PcSystemInfo | null>(null);
  const [pcBusy, setPcBusy] = useState(false);
  const [pcPath, setPcPath] = useState("");
  const [pcListing, setPcListing] = useState<PcDirectory | null>(null);
  const [pcReadText, setPcReadText] = useState("");
  const [pcCommand, setPcCommand] = useState("");
  const [pcShell, setPcShell] = useState<"cmd" | "powershell">("cmd");
  const [pcOutput, setPcOutput] = useState("");
  const [pcProcesses, setPcProcesses] = useState<PcProcess[]>([]);
  const [pcScreenshot, setPcScreenshot] = useState("");

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [
        profileResult,
        historyResult,
        contactsResult,
        systemResult,
        webResult,
        callResult,
        formatResult,
        pcResult,
        pcSystemResult,
      ] = await Promise.all([
        api.profile.get(),
        api.history.status(),
        api.contacts.list(),
        api.systemCommands.list(),
        api.webCommands.list(),
        api.call.getSettings(),
        api.history.getFormat(),
        api.pc.status(),
        api.pc.systemInfo().catch(() => null),
      ]);

      setProfile(profileResult);
      setProfileDraft(profileResult);
      setHistory(historyResult);
      setContacts(contactsResult.contacts);
      setSystemCommands(systemResult.commands);
      setWebCommands(webResult.commands);
      setCallSettings(callResult);
      setCallDraft(callResult);
      setFormatSettings(formatResult.settings);
      setPcStatus(pcResult);
      setPcSystem(pcSystemResult);
      if (pcResult.enabled) {
        void api.pc
          .files("")
          .then((listing) => {
            if (!listing.error) {
              setPcListing(listing);
              setPcPath(listing.path ?? "");
            }
          })
          .catch(() => {
            // The home folder may be unavailable; the user can browse manually.
          });
      }
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not load settings.",
      );
    } finally {
      setLoading(false);
    }
  }, [notify]);

  useEffect(() => {
    if (open) void loadAll();
  }, [open, loadAll]);

  useEffect(() => {
    if (open) setTab(initialTab);
  }, [open, initialTab]);

  if (!open) return null;

  const updatePcSettings = async (patch: Partial<PcStatus>) => {
    try {
      const updated = await api.pc.updateSettings(patch);
      setPcStatus(updated);
      notify(
        "success",
        updated.enabled ? "PC access enabled." : "PC access disabled.",
      );
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not update PC access.",
      );
    }
  };

  const browsePc = async (path = pcPath) => {
    if (!pcStatus?.enabled) return;
    setPcBusy(true);
    try {
      const listing = await api.pc.files(path);
      if (listing.error) {
        notify("error", listing.error);
        return;
      }
      setPcListing(listing);
      setPcPath(listing.path ?? path);
      setPcReadText("");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not open that folder.",
      );
    } finally {
      setPcBusy(false);
    }
  };

  const openPcEntry = async (entry: PcFileEntry) => {
    if (!pcStatus?.enabled) return;
    const separator =
      (pcStatus.platform || "").toLowerCase() === "windows" ? "\\" : "/";
    const base = pcPath.replace(/[\\/]+$/, "");
    const full = base ? `${base}${separator}${entry.name}` : entry.name;
    if (entry.type === "folder") {
      await browsePc(full);
      return;
    }
    setPcBusy(true);
    try {
      const result = await api.pc.read(full);
      setPcReadText(result.error ?? result.content ?? "");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not read that file.",
      );
    } finally {
      setPcBusy(false);
    }
  };

  const runPcCommand = async (event: FormEvent) => {
    event.preventDefault();
    if (!pcCommand.trim()) return;
    setPcBusy(true);
    setPcOutput("");
    try {
      const result = await api.pc.run(pcCommand.trim(), pcShell, pcPath);
      setPcOutput(result.message);
      notify(
        result.success ? "success" : "error",
        result.success ? "Command finished." : "Command returned an error.",
      );
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not run the command.",
      );
    } finally {
      setPcBusy(false);
    }
  };

  const takePcScreenshot = async () => {
    setPcBusy(true);
    try {
      const result = await api.pc.screenshot();
      if (!result.success) {
        notify("error", result.message);
        return;
      }
      const dataUrl = result.data.dataUrl;
      if (typeof dataUrl === "string") setPcScreenshot(dataUrl);
      notify("success", result.message);
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not take a screenshot.",
      );
    } finally {
      setPcBusy(false);
    }
  };

  const refreshPcProcesses = async () => {
    setPcBusy(true);
    try {
      const result = await api.pc.processes(30);
      setPcProcesses(result.processes);
      notify("success", "Process list refreshed.");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not read processes.",
      );
    } finally {
      setPcBusy(false);
    }
  };

  const lockPc = async () => {
    setPcBusy(true);
    try {
      const result = await api.pc.lock();
      notify(result.success ? "success" : "error", result.message);
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not lock the PC.",
      );
    } finally {
      setPcBusy(false);
    }
  };

  const saveProfile = async (event: FormEvent) => {
    event.preventDefault();
    setSavingProfile(true);
    try {
      const updated = await api.profile.update(profileDraft);
      setProfile(updated);
      setProfileDraft(updated);
      notify("success", "Profile saved.");
      setPersonalTab("profile");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not save profile.",
      );
    } finally {
      setSavingProfile(false);
    }
  };

  const addContact = async (event: FormEvent) => {
    event.preventDefault();
    if (!newContact.name.trim() || !newContact.phone.trim()) {
      notify("error", "Enter both a contact name and phone number.");
      return;
    }
    try {
      const result = await api.contacts.create(
        newContact.name.trim(),
        newContact.phone.trim(),
      );
      setContacts(result.contacts);
      setNewContact({ name: "", phone: "" });
      notify("success", result.message || "Contact saved.");
      setContactTab("list");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not save the contact.",
      );
    }
  };

  const deleteContact = async (id: number) => {
    try {
      const result = await api.contacts.remove(id);
      setContacts(result.contacts);
      notify("success", "Contact deleted.");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not delete the contact.",
      );
    }
  };

  const addSystemCommand = async (event: FormEvent) => {
    event.preventDefault();
    if (!newSystem.name.trim() || !newSystem.path.trim()) {
      notify("error", "Enter a keyword and a path.");
      return;
    }
    try {
      const result = await api.systemCommands.create(
        newSystem.name.trim(),
        newSystem.path.trim(),
      );
      setSystemCommands(result.commands);
      setNewSystem({ name: "", path: "" });
      notify("success", "System command added.");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not add the command.",
      );
    }
  };

  const deleteSystemCommand = async (id: number) => {
    try {
      const result = await api.systemCommands.remove(id);
      setSystemCommands(result.commands);
      notify("success", "System command deleted.");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not delete the command.",
      );
    }
  };

  const addWebCommand = async (event: FormEvent) => {
    event.preventDefault();
    if (!newWeb.name.trim() || !newWeb.url.trim()) {
      notify("error", "Enter a keyword and a URL.");
      return;
    }
    try {
      const result = await api.webCommands.create(
        newWeb.name.trim(),
        newWeb.url.trim(),
      );
      setWebCommands(result.commands);
      setNewWeb({ name: "", url: "" });
      notify("success", "Web command added.");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not add the command.",
      );
    }
  };

  const deleteWebCommand = async (id: number) => {
    try {
      const result = await api.webCommands.remove(id);
      setWebCommands(result.commands);
      notify("success", "Web command deleted.");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not delete the command.",
      );
    }
  };

  const toggleHistory = async (enabled: boolean) => {
    try {
      const result = await api.history.setEnabled(enabled);
      setHistory(result);
      notify("success", enabled ? "Chat history enabled." : "Chat history disabled.");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not update chat history.",
      );
    }
  };

  const refreshHistory = async () => {
    try {
      setHistory(await api.history.status());
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not read chat history status.",
      );
    }
  };

  const clearHistory = async () => {
    if (!window.confirm("Clear saved chat history from MongoDB?")) return;
    try {
      const result = await api.history.clear();
      notify(
        result.success ? "success" : "error",
        result.success ? "Chat history cleared." : "Could not clear chat history.",
      );
      await refreshHistory();
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not clear chat history.",
      );
    }
  };

  const saveCallPreferences = async (event: FormEvent) => {
    event.preventDefault();
    setSavingCalls(true);
    try {
      const updated = await api.call.updateSettings({
        provider: callDraft.provider,
        country_code: callDraft.country_code,
        message: callDraft.message,
        twilio_sid: callDraft.twilio_sid,
        twilio_token: callDraft.twilio_token,
        twilio_from: callDraft.twilio_from,
      });
      setCallSettings(updated);
      setCallDraft(updated);
      notify("success", "Call settings saved.");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not save call settings.",
      );
    } finally {
      setSavingCalls(false);
    }
  };

  const placeCall = async (event: FormEvent) => {
    event.preventDefault();
    const target = callTarget.trim();
    if (!target) {
      notify("error", "Enter a contact name, a phone number, or 'random'.");
      return;
    }
    setCalling(true);
    try {
      const result = await api.call.place(target);
      notify(result.success ? "success" : "error", result.message);
      if (result.success) setCallTarget("");
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not place the call.",
      );
    } finally {
      setCalling(false);
    }
  };

  const changeFormatMode = async (mode: HistoryFormatSettings["mode"]) => {
    try {
      const result = await api.history.setFormat(mode);
      setFormatSettings(result.settings);
      notify(
        "success",
        mode === "off"
          ? "Weekly formatting disabled."
          : mode === "archive"
            ? "Weekly archive enabled. Old chats become weekly digests."
            : "Weekly cleanup enabled. Old chats are deleted each week.",
      );
    } catch (error) {
      notify(
        "error",
        error instanceof Error
          ? error.message
          : "Could not update weekly formatting.",
      );
    }
  };

  const runFormatNow = async () => {
    setFormatting(true);
    try {
      const result = await api.history.runFormat(
        formatSettings.mode === "off" ? undefined : formatSettings.mode,
      );
      notify(result.success ? "success" : "error", result.message);
      if (result.success) {
        const updated = await api.history.getFormat();
        setFormatSettings(updated.settings);
        await refreshHistory();
      }
    } catch (error) {
      notify(
        "error",
        error instanceof Error ? error.message : "Could not format the history.",
      );
    } finally {
      setFormatting(false);
    }
  };

  const historyStatusText = history

    ? [
        history.enabled ? "enabled" : "disabled",
        history.uriConfigured ? "MongoDB URI configured" : "MongoDB URI missing",
        history.enabled
          ? history.connected
            ? "connected"
            : "not connected"
          : null,
        history.error ?? null,
      ]
        .filter(Boolean)
        .join(" | ")
    : "checking...";

  return (
    <div className="modal-backdrop-custom" onClick={onClose}>
      <div
        className={`settings-modal glass-effect ${privacyMode ? "privacy-active" : ""}`}
        role="dialog"
        aria-modal="true"
        aria-labelledby="settings-title"
        onClick={(event) => event.stopPropagation()}
      >
        <div className="modal-header">
          <h5 className="modal-title" id="settings-title">
            Assistant Settings
          </h5>
          <button
            type="button"
            className="btn btn-sm btn-glow-red"
            onClick={onClose}
            aria-label="Close settings"
          >
            <i className="bi bi-x-lg" />
          </button>
        </div>

        <div className="modal-body">
          <div className="tab-row" role="tablist">
            <button
              type="button"
              className={`tab-button ${tab === "personal" ? "active" : ""}`}
              onClick={() => setTab("personal")}
            >
              Personal
            </button>
            <button
              type="button"
              className={`tab-button ${tab === "commands" ? "active" : ""}`}
              onClick={() => setTab("commands")}
            >
              Commands
            </button>
            <button
              type="button"
              className={`tab-button ${tab === "phonebook" ? "active" : ""}`}
              onClick={() => setTab("phonebook")}
            >
              Phone Book
            </button>
            <button
              type="button"
              className={`tab-button ${tab === "calls" ? "active" : ""}`}
              onClick={() => setTab("calls")}
            >
              Calls
            </button>
            <button
              type="button"
              className={`tab-button ${tab === "history" ? "active" : ""}`}
              onClick={() => setTab("history")}
            >
              History
            </button>
            <button
              type="button"
              className={`tab-button ${tab === "pc" ? "active" : ""}`}
              onClick={() => setTab("pc")}
            >
              PC Access
            </button>
          </div>

          {loading && <p className="settings-hint">Loading settings…</p>}

          {tab === "personal" && (
            <div className="panel-grid">
              <div className="pill-tabs" role="tablist">
                <button
                  type="button"
                  className={`pill-button ${personalTab === "profile" ? "active" : ""}`}
                  onClick={() => setPersonalTab("profile")}
                >
                  Profile
                </button>
                <button
                  type="button"
                  className={`pill-button ${personalTab === "edit" ? "active" : ""}`}
                  onClick={() => setPersonalTab("edit")}
                >
                  Edit
                </button>
              </div>

              <div className="panel-content">
                {personalTab === "profile" ? (
                  <div className="p-2">
                    <p className="settings-hint">
                      Your personal details are stored by the Wanda backend.
                    </p>

                    <div className="mt-3">
                      <p>
                        <strong>Name: </strong>
                        <span id="OwnerName" className="text-capitalize">
                          {privacyMode ? "Hidden in Privacy Mode" : profile.name || "—"}
                        </span>
                      </p>
                      <p>
                        <strong>Designation: </strong>
                        <span id="Designation">
                          {privacyMode ? "Hidden in Privacy Mode" : profile.designation || "—"}
                        </span>
                      </p>
                      <p>
                        <strong>Mobile No: </strong>
                        <span id="MobileNo">
                          {privacyMode ? "Hidden in Privacy Mode" : profile.mobile || "—"}
                        </span>
                      </p>
                      <p>
                        <strong>Email: </strong>
                        <span id="Email">
                          {privacyMode ? "Hidden in Privacy Mode" : profile.email || "—"}
                        </span>
                      </p>
                      <p>
                        <strong>City: </strong>
                        <span id="City" className="text-capitalize">
                          {privacyMode ? "Hidden in Privacy Mode" : profile.city || "—"}
                        </span>
                      </p>
                    </div>

                    <hr style={{ borderColor: "rgba(255,255,255,0.2)" }} />

                    <div className="mt-3">
                      <h6 className="settings-section-title">
                        Chat History (MongoDB)
                      </h6>
                      <p
                        id="ChatHistoryStatusText"
                        className="settings-hint"
                        style={{ fontSize: 13, opacity: 0.9 }}
                      >
                        Status: {historyStatusText}
                      </p>
                      <div className="form-check form-switch">
                        <input
                          className="form-check-input"
                          type="checkbox"
                          id="ChatHistoryToggle"
                          checked={Boolean(history?.enabled)}
                          onChange={(event) => void toggleHistory(event.target.checked)}
                        />
                        <label
                          className="form-check-label"
                          htmlFor="ChatHistoryToggle"
                        >
                          Save chat history to MongoDB
                        </label>
                      </div>
                      <div
                        className="mt-2"
                        style={{ display: "flex", gap: 8, flexWrap: "wrap" }}
                      >
                        <button
                          id="RefreshChatHistoryBtn"
                          type="button"
                          className="btn btn-sm btn-glow"
                          onClick={() => void refreshHistory()}
                        >
                          Refresh Status
                        </button>
                        <button
                          id="ClearChatHistoryBtn"
                          type="button"
                          className="btn btn-sm btn-glow-red"
                          onClick={() => void clearHistory()}
                        >
                          Clear History
                        </button>
                      </div>
                    </div>
                  </div>
                ) : (
                  <form className="p-2" onSubmit={saveProfile}>
                    <p className="settings-hint">
                      Update your personal details below.
                    </p>
                    <div className="mb-3 mt-3">
                      <input
                        type={privacyMode ? "password" : "text"}
                        className="form-control glassy-form"
                        id="InputOwnerName"
                        placeholder="enter your name"
                        value={profileDraft.name}
                        onChange={(event) =>
                          setProfileDraft((current) => ({
                            ...current,
                            name: event.target.value,
                          }))
                        }
                      />
                    </div>
                    <div className="mb-3">
                      <input
                        type={privacyMode ? "password" : "text"}
                        className="form-control glassy-form"
                        id="InputDesignation"
                        placeholder="enter designation"
                        value={profileDraft.designation}
                        onChange={(event) =>
                          setProfileDraft((current) => ({
                            ...current,
                            designation: event.target.value,
                          }))
                        }
                      />
                    </div>
                    <div className="mb-3">
                      <input
                        type={privacyMode ? "password" : "tel"}
                        className="form-control glassy-form"
                        id="InputMobileNo"
                        placeholder="enter mobile no"
                        value={profileDraft.mobile}
                        onChange={(event) =>
                          setProfileDraft((current) => ({
                            ...current,
                            mobile: event.target.value,
                          }))
                        }
                      />
                    </div>
                    <div className="mb-3">
                      <input
                        type={privacyMode ? "password" : "email"}
                        className="form-control glassy-form"
                        id="InputEmail"
                        placeholder="enter email"
                        value={profileDraft.email}
                        onChange={(event) =>
                          setProfileDraft((current) => ({
                            ...current,
                            email: event.target.value,
                          }))
                        }
                      />
                    </div>
                    <div className="mb-3">
                      <input
                        type={privacyMode ? "password" : "text"}
                        className="form-control glassy-form"
                        id="InputCity"
                        placeholder="enter city"
                        value={profileDraft.city}
                        onChange={(event) =>
                          setProfileDraft((current) => ({
                            ...current,
                            city: event.target.value,
                          }))
                        }
                      />
                    </div>
                    <div className="text-center mt-4">
                      <button
                        id="UpdateBtn"
                        className="btn btn-glow px-4"
                        type="submit"
                        disabled={savingProfile}
                      >
                        {savingProfile ? "Saving…" : "Submit"}
                      </button>
                    </div>
                  </form>
                )}
              </div>
            </div>
          )}

          {tab === "commands" && (
            <div className="panel-grid">
              <div className="pill-tabs" role="tablist">
                <button
                  type="button"
                  className={`pill-button ${commandTab === "system" ? "active" : ""}`}
                  onClick={() => setCommandTab("system")}
                >
                  System
                </button>
                <button
                  type="button"
                  className={`pill-button ${commandTab === "web" ? "active" : ""}`}
                  onClick={() => setCommandTab("web")}
                >
                  Web
                </button>
              </div>

              <div className="panel-content">
                {commandTab === "system" ? (
                  <div className="p-2">
                    <p className="settings-hint">Add your new system commands.</p>
                    <form className="d-flex flex-wrap gap-2 mt-2" onSubmit={addSystemCommand}>
                      <input
                        type="text"
                        className="form-control glassy-form flex-grow-1"
                        id="SysCommandKey"
                        placeholder="keyword eg: notepad"
                        value={newSystem.name}
                        onChange={(event) =>
                          setNewSystem((current) => ({
                            ...current,
                            name: event.target.value,
                          }))
                        }
                      />
                      <input
                        type="text"
                        className="form-control glassy-form flex-grow-1"
                        id="SysCommandValue"
                        placeholder="Path eg: c:/notepad.exe"
                        value={newSystem.path}
                        onChange={(event) =>
                          setNewSystem((current) => ({
                            ...current,
                            path: event.target.value,
                          }))
                        }
                      />
                      <button
                        id="SysCommandAddBtn"
                        className="btn btn-glow"
                        type="submit"
                      >
                        Add
                      </button>
                    </form>

                    <div className="table-responsive table-scroll mt-3">
                      <table className="table vision-table">
                        <thead>
                          <tr>
                            <th scope="col">#</th>
                            <th scope="col">Keyword</th>
                            <th scope="col">Path</th>
                            <th scope="col">Delete</th>
                          </tr>
                        </thead>
                        <tbody id="TableData">
                          {systemCommands.length === 0 ? (
                            <tr>
                              <td colSpan={4} className="text-center settings-hint">
                                No system commands yet.
                              </td>
                            </tr>
                          ) : (
                            systemCommands.map((command, index) => (
                              <tr key={command.id}>
                                <td>{index + 1}</td>
                                <td>{command.name}</td>
                                <td className="text-break">{command.path}</td>
                                <td>
                                  <button
                                    type="button"
                                    className="btn btn-sm btn-glow-red"
                                    onClick={() => void deleteSystemCommand(command.id)}
                                    aria-label={`Delete ${command.name}`}
                                  >
                                    <i className="bi bi-trash" />
                                  </button>
                                </td>
                              </tr>
                            ))
                          )}
                        </tbody>
                      </table>
                    </div>
                  </div>
                ) : (
                  <div className="p-2">
                    <p className="settings-hint">Add your new web commands.</p>
                    <form className="d-flex flex-wrap gap-2 mt-2" onSubmit={addWebCommand}>
                      <input
                        type="text"
                        className="form-control glassy-form flex-grow-1"
                        id="WebCommandKey"
                        placeholder="keyword eg: google"
                        value={newWeb.name}
                        onChange={(event) =>
                          setNewWeb((current) => ({
                            ...current,
                            name: event.target.value,
                          }))
                        }
                      />
                      <input
                        type="text"
                        className="form-control glassy-form flex-grow-1"
                        id="WebCommandValue"
                        placeholder="Link eg: www.google.com"
                        value={newWeb.url}
                        onChange={(event) =>
                          setNewWeb((current) => ({
                            ...current,
                            url: event.target.value,
                          }))
                        }
                      />
                      <button
                        id="WebCommandAddBtn"
                        className="btn btn-glow"
                        type="submit"
                      >
                        Add
                      </button>
                    </form>

                    <div className="table-responsive table-scroll mt-3">
                      <table className="table vision-table">
                        <thead>
                          <tr>
                            <th scope="col">#</th>
                            <th scope="col">Keyword</th>
                            <th scope="col">Url</th>
                            <th scope="col">Delete</th>
                          </tr>
                        </thead>
                        <tbody id="WebTableData">
                          {webCommands.length === 0 ? (
                            <tr>
                              <td colSpan={4} className="text-center settings-hint">
                                No web commands yet.
                              </td>
                            </tr>
                          ) : (
                            webCommands.map((command, index) => (
                              <tr key={command.id}>
                                <td>{index + 1}</td>
                                <td>{command.name}</td>
                                <td className="text-break">{command.url}</td>
                                <td>
                                  <button
                                    type="button"
                                    className="btn btn-sm btn-glow-red"
                                    onClick={() => void deleteWebCommand(command.id)}
                                    aria-label={`Delete ${command.name}`}
                                  >
                                    <i className="bi bi-trash" />
                                  </button>
                                </td>
                              </tr>
                            ))
                          )}
                        </tbody>
                      </table>
                    </div>
                  </div>
                )}
              </div>
            </div>
          )}

          {tab === "phonebook" && (
            <div className="panel-grid">
              <div className="pill-tabs" role="tablist">
                <button
                  type="button"
                  className={`pill-button ${contactTab === "list" ? "active" : ""}`}
                  onClick={() => setContactTab("list")}
                >
                  Contacts
                </button>
                <button
                  type="button"
                  className={`pill-button ${contactTab === "add" ? "active" : ""}`}
                  onClick={() => setContactTab("add")}
                >
                  Add Contacts
                </button>
              </div>

              <div className="panel-content">
                {contactTab === "list" ? (
                  <div className="p-2">
                    <p className="settings-hint">Your personal contacts.</p>
                    <div className="table-responsive table-scroll mt-3">
                      <table className="table vision-table">
                        <thead>
                          <tr>
                            <th scope="col">#</th>
                            <th scope="col">Name</th>
                            <th scope="col">Mobile No</th>
                            <th scope="col">Delete</th>
                          </tr>
                        </thead>
                        <tbody id="ContactTableData">
                          {contacts.length === 0 ? (
                            <tr>
                              <td colSpan={4} className="text-center settings-hint">
                                No contacts yet.
                              </td>
                            </tr>
                          ) : (
                            contacts.map((contact, index) => (
                              <tr key={contact.id}>
                                <td>{index + 1}</td>
                                <td>{privacyMode ? "Hidden" : contact.name}</td>
                                <td>{privacyMode ? "Hidden" : contact.phone}</td>
                                <td>
                                  <button
                                    type="button"
                                    className="btn btn-sm btn-glow-red"
                                    onClick={() => void deleteContact(contact.id)}
                                    aria-label={
                                      privacyMode ? "Delete contact" : `Delete ${contact.name}`
                                    }
                                  >
                                    <i className="bi bi-trash" />
                                  </button>
                                </td>
                              </tr>
                            ))
                          )}
                        </tbody>
                      </table>
                    </div>
                  </div>
                ) : (
                  <form className="p-2" onSubmit={addContact}>
                    <p className="settings-hint">
                      Add a new contact. Name and mobile number are required.
                    </p>
                    <div className="mb-3 mt-3">
                      <input
                        type="text"
                        className="form-control glassy-form"
                        id="InputContactName"
                        placeholder="enter name"
                        value={newContact.name}
                        onChange={(event) =>
                          setNewContact((current) => ({
                            ...current,
                            name: event.target.value,
                          }))
                        }
                      />
                    </div>
                    <div className="mb-3">
                      <input
                        type="tel"
                        className="form-control glassy-form"
                        id="InputContactMobileNo"
                        placeholder="enter mobile no"
                        value={newContact.phone}
                        onChange={(event) =>
                          setNewContact((current) => ({
                            ...current,
                            phone: event.target.value,
                          }))
                        }
                      />
                    </div>
                    <div className="text-center mt-4">
                      <button
                        id="AddContactBtn"
                        className="btn btn-glow px-4"
                        type="submit"
                      >
                        Submit
                      </button>
                    </div>
                  </form>
                )}
              </div>
            </div>
          )}
          {tab === "calls" && (
            <div className="p-2">
              <p className="settings-hint">
                Choose how Wanda should place calls. “Phone Link” uses your
                Windows dialer, “WhatsApp” opens the WhatsApp call screen, and
                “Twilio” places a real call from a number you control.
              </p>

              <form onSubmit={saveCallPreferences} className="mt-3">
                <div className="settings-grid">
                  <label className="settings-field">
                    <span>Provider</span>
                    <select
                      className="form-select glassy-form"
                      value={callDraft.provider}
                      onChange={(event) =>
                        setCallDraft((current) => ({
                          ...current,
                          provider: event.target
                            .value as CallSettings["provider"],
                        }))
                      }
                    >
                      <option value="phone_link">Phone Link / system dialer</option>
                      <option value="whatsapp">WhatsApp</option>
                      <option value="twilio">Twilio (real call)</option>
                    </select>
                  </label>

                  <label className="settings-field">
                    <span>Default country code</span>
                    <input
                      type="text"
                      className="form-control glassy-form"
                      placeholder="+92"
                      value={callDraft.country_code}
                      onChange={(event) =>
                        setCallDraft((current) => ({
                          ...current,
                          country_code: event.target.value,
                        }))
                      }
                    />
                  </label>
                </div>

                <label className="settings-field mt-3">
                  <span>Message spoken when the call connects</span>
                  <textarea
                    className="form-control glassy-form"
                    rows={2}
                    value={callDraft.message}
                    onChange={(event) =>
                      setCallDraft((current) => ({
                        ...current,
                        message: event.target.value,
                      }))
                    }
                  />
                </label>

                {callDraft.provider === "twilio" && (
                  <div className="settings-grid mt-3">
                    <label className="settings-field">
                      <span>Twilio Account SID</span>
                      <input
                        type="text"
                        className="form-control glassy-form"
                        placeholder="ACxxxxxxxxxxxxxxxx"
                        value={callDraft.twilio_sid}
                        onChange={(event) =>
                          setCallDraft((current) => ({
                            ...current,
                            twilio_sid: event.target.value,
                          }))
                        }
                      />
                    </label>
                    <label className="settings-field">
                      <span>Twilio Auth Token</span>
                      <input
                        type="password"
                        className="form-control glassy-form"
                        placeholder="auth token"
                        value={callDraft.twilio_token}
                        onChange={(event) =>
                          setCallDraft((current) => ({
                            ...current,
                            twilio_token: event.target.value,
                          }))
                        }
                      />
                    </label>
                    <label className="settings-field">
                      <span>Twilio From number</span>
                      <input
                        type="text"
                        className="form-control glassy-form"
                        placeholder="+1xxxxxxxxxx"
                        value={callDraft.twilio_from}
                        onChange={(event) =>
                          setCallDraft((current) => ({
                            ...current,
                            twilio_from: event.target.value,
                          }))
                        }
                      />
                    </label>
                  </div>
                )}

                <div className="d-flex align-items-center gap-3 mt-3 flex-wrap">
                  <button
                    className="btn btn-glow px-4"
                    type="submit"
                    disabled={savingCalls}
                  >
                    {savingCalls ? "Saving…" : "Save call settings"}
                  </button>
                  <span className="settings-hint">
                    Twilio credentials:{" "}
                    {callSettings.twilio_configured ? "configured" : "not configured"}
                  </span>
                </div>
              </form>

              <hr style={{ borderColor: "rgba(255,255,255,0.2)" }} />

              <h6 className="settings-section-title">Quick call</h6>
              <p className="settings-hint">
                Enter a saved contact name, a phone number (for example
                +923001234567), or <strong>random</strong> to call a random
                contact from your phone book.
              </p>
              <form className="d-flex flex-wrap gap-2 mt-2" onSubmit={placeCall}>
                <input
                  type="text"
                  className="form-control glassy-form flex-grow-1"
                  placeholder="name, +923001234567, or random"
                  value={callTarget}
                  onChange={(event) => setCallTarget(event.target.value)}
                />
                <button
                  className="btn btn-glow-red px-4"
                  type="submit"
                  disabled={calling}
                >
                  {calling ? (
                    "Calling…"
                  ) : (
                    <>
                      <i className="bi bi-telephone-fill me-1" /> Call
                    </>
                  )}
                </button>
              </form>
              <p className="settings-hint mt-2">
                You can also say: “call random person”, “call Ali”, or “call
                03001234567”.
              </p>
            </div>
          )}

          {tab === "history" && (
            <div className="p-2">
              <h6 className="settings-section-title">Saved chat history</h6>
              <p className="settings-hint">Status: {historyStatusText}</p>
              <div className="form-check form-switch">
                <input
                  className="form-check-input"
                  type="checkbox"
                  id="HistoryTabToggle"
                  checked={Boolean(history?.enabled)}
                  onChange={(event) => void toggleHistory(event.target.checked)}
                />
                <label className="form-check-label" htmlFor="HistoryTabToggle">
                  Save chat history to MongoDB
                </label>
              </div>

              <hr style={{ borderColor: "rgba(255,255,255,0.2)" }} />

              <h6 className="settings-section-title">Weekly formatting</h6>
              <p className="settings-hint">
                At the start of every new week Wanda can tidy the previous
                week. Archive keeps a compact weekly digest, while Clean deletes
                the old messages.
              </p>

              <div className="format-options mt-3">
                {(
                  [
                    {
                      mode: "off" as const,
                      icon: "bi-slash-circle",
                      title: "Off",
                      text: "Keep every message exactly as it is.",
                    },
                    {
                      mode: "archive" as const,
                      icon: "bi-archive",
                      title: "Archive weekly",
                      text: "Create a weekly digest and remove the raw messages.",
                    },
                    {
                      mode: "clear" as const,
                      icon: "bi-trash3",
                      title: "Clean weekly",
                      text: "Delete messages older than the current week.",
                    },
                  ]
                ).map((option) => (
                  <button
                    key={option.mode}
                    type="button"
                    className={`format-option ${
                      formatSettings.mode === option.mode ? "active" : ""
                    }`}
                    onClick={() => void changeFormatMode(option.mode)}
                  >
                    <i className={`bi ${option.icon}`} />
                    <strong>{option.title}</strong>
                    <small>{option.text}</small>
                  </button>
                ))}
              </div>

              <p className="settings-hint mt-3">
                Last formatted:{" "}
                {formatSettings.lastRun
                  ? new Date(formatSettings.lastRun).toLocaleString()
                  : "never"}
              </p>

              <div className="d-flex flex-wrap gap-2 mt-2">
                <button
                  type="button"
                  className="btn btn-glow"
                  onClick={() => void runFormatNow()}
                  disabled={formatting || !history?.enabled}
                >
                  {formatting ? "Formatting…" : "Format now"}
                </button>
                <button
                  type="button"
                  className="btn btn-glow-red"
                  onClick={() => void clearHistory()}
                >
                  Clear all history
                </button>
                <button
                  type="button"
                  className="btn btn-ghost"
                  onClick={() => void refreshHistory()}
                >
                  Refresh status
                </button>
              </div>
            </div>
          )}

          {tab === "pc" && (
            <div className="p-2 pc-panel">
              <div className="d-flex justify-content-between align-items-start gap-3">
                <div>
                  <h6 className="settings-section-title">PC access</h6>
                  <p className="settings-hint">
                    Let Wanda browse files, read and write documents, run
                    commands, take screenshots, inspect processes and control
                    apps on this computer.
                  </p>
                </div>
                <div className="form-check form-switch">
                  <input
                    className="form-check-input"
                    type="checkbox"
                    id="PcAccessToggle"
                    checked={Boolean(pcStatus?.enabled)}
                    onChange={(event) =>
                      void updatePcSettings({ enabled: event.target.checked })
                    }
                  />
                  <label className="form-check-label" htmlFor="PcAccessToggle">
                    Enabled
                  </label>
                </div>
              </div>

              <div className="form-check form-switch mt-2">
                <input
                  className="form-check-input"
                  type="checkbox"
                  id="PcConfirmToggle"
                  checked={Boolean(pcStatus?.confirmDangerous)}
                  onChange={(event) =>
                    void updatePcSettings({
                      confirmDangerous: event.target.checked,
                    })
                  }
                />
                <label className="form-check-label" htmlFor="PcConfirmToggle">
                  Ask before deleting, overwriting, closing apps or running shell
                  commands
                </label>
              </div>

              {!pcStatus?.enabled ? (
                <p className="settings-hint mt-3">
                  PC access is off. Turn it on to use the tools below.
                </p>
              ) : (
                <>
                  <hr style={{ borderColor: "rgba(255,255,255,0.2)" }} />
                  <h6 className="settings-section-title">Quick actions</h6>
                  <div className="d-flex flex-wrap gap-2">
                    <button
                      type="button"
                      className="btn btn-glow"
                      onClick={() => void takePcScreenshot()}
                      disabled={pcBusy}
                    >
                      <i className="bi bi-camera me-1" /> Screenshot
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost"
                      onClick={() => void refreshPcProcesses()}
                      disabled={pcBusy}
                    >
                      <i className="bi bi-cpu me-1" /> Processes
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost"
                      onClick={() => void lockPc()}
                      disabled={pcBusy}
                    >
                      <i className="bi bi-lock me-1" /> Lock PC
                    </button>
                    <button
                      type="button"
                      className="btn btn-ghost"
                      onClick={() => {
                        void api.pc
                          .systemInfo()
                          .then(setPcSystem)
                          .catch((error) =>
                            notify(
                              "error",
                              error instanceof Error
                                ? error.message
                                : "Could not refresh system info.",
                            ),
                          );
                      }}
                      disabled={pcBusy}
                    >
                      <i className="bi bi-info-circle me-1" /> Refresh info
                    </button>
                  </div>

                  {pcScreenshot && (
                    <img
                      src={pcScreenshot}
                      alt="Latest screenshot"
                      className="pc-screenshot mt-3"
                    />
                  )}

                  {pcSystem && (
                    <div className="pc-info mt-3">
                      <div>
                        {pcSystem.platform} {pcSystem.release} (
                        {pcSystem.machine || "unknown"})
                      </div>
                      <div>
                        {pcSystem.user}@{pcSystem.hostname} ·{" "}
                        {pcSystem.cpuCount ?? "?"} cores · Python{" "}
                        {pcSystem.python}
                      </div>
                      {pcSystem.memory && (
                        <div>
                          RAM: {pcSystem.memory.availableText} free of{" "}
                          {pcSystem.memory.totalText} (
                          {pcSystem.memory.percent}% used)
                        </div>
                      )}
                      {pcSystem.disks?.slice(0, 3).map((disk) => (
                        <div key={disk.mountpoint}>
                          Disk {disk.mountpoint}: {disk.freeText} free of{" "}
                          {disk.totalText} ({disk.percent}% used)
                        </div>
                      ))}
                      {pcSystem.battery && (
                        <div>
                          Battery: {pcSystem.battery.percent}%{" "}
                          {pcSystem.battery.plugged
                            ? "(plugged in)"
                            : "(on battery)"}
                        </div>
                      )}
                    </div>
                  )}

                  <hr style={{ borderColor: "rgba(255,255,255,0.2)" }} />
                  <h6 className="settings-section-title">Files</h6>
                  <div className="d-flex gap-2">
                    <input
                      className="form-control"
                      value={pcPath}
                      onChange={(event) => setPcPath(event.target.value)}
                      placeholder="C:\Users\..."
                    />
                    <button
                      type="button"
                      className="btn btn-glow"
                      onClick={() => void browsePc()}
                      disabled={pcBusy}
                    >
                      Go
                    </button>
                  </div>

                  {pcListing && (
                    <div className="pc-file-list mt-2">
                      {pcListing.entries?.map((entry) => (
                        <button
                          key={`${entry.type}-${entry.name}`}
                          type="button"
                          className="pc-file-row"
                          onClick={() => void openPcEntry(entry)}
                        >
                          <i
                            className={`bi ${
                              entry.type === "folder"
                                ? "bi-folder2-open"
                                : "bi-file-earmark"
                            }`}
                          />
                          <span>{entry.name}</span>
                          <small>{entry.sizeText}</small>
                        </button>
                      ))}
                      {!pcListing.entries?.length && (
                        <p className="settings-hint">This folder is empty.</p>
                      )}
                    </div>
                  )}

                  {pcReadText && (
                    <pre className="pc-output mt-2">{pcReadText}</pre>
                  )}

                  <hr style={{ borderColor: "rgba(255,255,255,0.2)" }} />
                  <h6 className="settings-section-title">Run a command</h6>
                  <form onSubmit={runPcCommand} className="d-flex gap-2">
                    <select
                      className="form-select"
                      style={{ maxWidth: 150 }}
                      value={pcShell}
                      onChange={(event) =>
                        setPcShell(event.target.value as "cmd" | "powershell")
                      }
                    >
                      <option value="cmd">CMD</option>
                      <option value="powershell">PowerShell</option>
                    </select>
                    <input
                      className="form-control"
                      value={pcCommand}
                      onChange={(event) => setPcCommand(event.target.value)}
                      placeholder="ipconfig"
                    />
                    <button
                      type="submit"
                      className="btn btn-glow"
                      disabled={pcBusy}
                    >
                      Run
                    </button>
                  </form>
                  {pcOutput && <pre className="pc-output mt-2">{pcOutput}</pre>}

                  {pcProcesses.length > 0 && (
                    <>
                      <h6 className="settings-section-title mt-3">
                        Processes
                      </h6>
                      <div className="pc-file-list">
                        {pcProcesses.slice(0, 15).map((process) => (
                          <div
                            key={`${process.pid}-${process.name}`}
                            className="pc-file-row"
                          >
                            <i className="bi bi-gear" />
                            <span>{process.name}</span>
                            <small>
                              PID {process.pid} · {process.memoryText}
                            </small>
                          </div>
                        ))}
                      </div>
                    </>
                  )}
                </>
              )}
            </div>
          )}
        </div>
      </div>
    </div>
  );
}
