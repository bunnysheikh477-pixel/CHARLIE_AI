"use client";

import { FormEvent, useCallback, useEffect, useState } from "react";

import { api } from "@/lib/api";
import type {
  Contact,
  HistoryStatus,
  Profile,
  SystemCommand,
  WebCommand,
} from "@/lib/types";

type MainTab = "personal" | "commands" | "phonebook";
type PersonalTab = "profile" | "edit";
type CommandTab = "system" | "web";
type ContactTab = "list" | "add";

interface SettingsModalProps {
  open: boolean;
  onClose: () => void;
  notify: (kind: "success" | "error", message: string) => void;
}

const EMPTY_PROFILE: Profile = {
  name: "",
  designation: "",
  mobile: "",
  email: "",
  city: "",
};

export default function SettingsModal({
  open,
  onClose,
  notify,
}: SettingsModalProps) {
  const [tab, setTab] = useState<MainTab>("personal");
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

  const loadAll = useCallback(async () => {
    setLoading(true);
    try {
      const [profileResult, historyResult, contactsResult, systemResult, webResult] =
        await Promise.all([
          api.profile.get(),
          api.history.status(),
          api.contacts.list(),
          api.systemCommands.list(),
          api.webCommands.list(),
        ]);

      setProfile(profileResult);
      setProfileDraft(profileResult);
      setHistory(historyResult);
      setContacts(contactsResult.contacts);
      setSystemCommands(systemResult.commands);
      setWebCommands(webResult.commands);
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

  if (!open) return null;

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
        className="settings-modal glass-effect"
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
                      Your personal details are stored by the Vision backend.
                    </p>

                    <div className="mt-3">
                      <p>
                        <strong>Name: </strong>
                        <span id="OwnerName" className="text-capitalize">
                          {profile.name || "—"}
                        </span>
                      </p>
                      <p>
                        <strong>Designation: </strong>
                        <span id="Designation">{profile.designation || "—"}</span>
                      </p>
                      <p>
                        <strong>Mobile No: </strong>
                        <span id="MobileNo">{profile.mobile || "—"}</span>
                      </p>
                      <p>
                        <strong>Email: </strong>
                        <span id="Email">{profile.email || "—"}</span>
                      </p>
                      <p>
                        <strong>City: </strong>
                        <span id="City" className="text-capitalize">
                          {profile.city || "—"}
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
                        type="text"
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
                        type="text"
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
                        type="tel"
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
                        type="email"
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
                        type="text"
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
                                <td>{contact.name}</td>
                                <td>{contact.phone}</td>
                                <td>
                                  <button
                                    type="button"
                                    className="btn btn-sm btn-glow-red"
                                    onClick={() => void deleteContact(contact.id)}
                                    aria-label={`Delete ${contact.name}`}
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
        </div>
      </div>
    </div>
  );
}
