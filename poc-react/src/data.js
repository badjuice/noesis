// Fictional sample data: the same records as the Django proof of concept's `seed` command.
// There is no backend here; changes live in memory until the page reloads.

const now = Date.now();
const ago = (days, hours = 0) => new Date(now - (days * 24 + hours) * 3600e3);

export const STATUSES = [
  ["pending", "Pending"],
  ["sent_repair", "Sent to repair"],
  ["awaiting_part", "Awaiting part / material"],
  ["partial", "Partially solved"],
  ["solved", "Solved"],
  ["unsolved", "Unsolved"],
  ["replacement", "Replacement necessary"],
];
export const STATUS_LABEL = Object.fromEntries([["", "No result yet"], ...STATUSES]);
export const FINAL = new Set(["solved", "unsolved", "replacement"]);
export const COMPUTER_KINDS = new Set(["desktop", "laptop"]);

export const technicians = [
  { id: 1, name: "Ana Lopes", email: "ana.lopes@example.cv" },
  { id: 2, name: "Rui Monteiro", email: "rui.monteiro@example.cv" },
];
export const me = technicians[0];

export const collaborators = {
  marta: { name: "Marta Silva", department: "Finance", role: "Accountant", extension: "4012", email: "marta@example.cv" },
  joao: { name: "João Tavares", department: "Urban Planning", role: "Architect", extension: "4031", email: "joao@example.cv" },
  carla: { name: "Carla Fortes", department: "Councillors' Office", role: "Secretary", extension: "4017", email: "carla@example.cv" },
  pedro: { name: "Pedro Gomes", department: "Human Resources", role: "Technician", extension: "4045", email: "pedro@example.cv" },
  lina: { name: "Lina Santos", department: "Reception", role: "Receptionist", extension: "4001", email: "lina@example.cv" },
};

export const equipment = {
  lap1: { asset: "CMS-0142", kind: "laptop", brand: "Toshiba", model: "Satellite Pro R50-C", serial: "5G123456Q", os: "Windows 11 Pro", location: "Meeting room" },
  pc1: { asset: "CMS-0087", kind: "desktop", brand: "HP", model: "ProDesk 400 G7", serial: "CZC1234XYZ", os: "Windows 10 Pro", location: "Finance, room 2" },
  prn1: { asset: "CMS-0203", kind: "printer", brand: "Kyocera", model: "TASKalfa 3253ci", serial: "VCF1234567", os: "", location: "2nd floor corridor" },
  pc2: { asset: "CMS-0110", kind: "desktop", brand: "Dell", model: "OptiPlex 3080", serial: "7HXQ123", os: "Windows 11 Pro", location: "Urban Planning" },
  mon1: { asset: "CMS-0155", kind: "monitor", brand: "Samsung", model: "S24R350", serial: "ZZ12AB34", os: "", location: "Reception" },
};

const t = (number, title, description, category, priority, requester, eq, assignee, status, openedAt, closedAt = null, starred = false, observations = "") => ({
  number, title, description, category, priority, requester, equipment: eq, assignee, status, openedAt, closedAt, starred, observations, log: [],
});

export const initialTickets = [
  t(1, "Prepare laptop for Teams meeting", "Set up the laptop in the meeting room for a **Microsoft Teams** video call at 10:00.", "Other", "normal", "carla", "lap1", 1, "solved", ago(27, 2), ago(27, 1)),
  t(2, "Printer jams on every A3 job", "Large printer on the 2nd floor jams with A3 paper.\n\nMaintenance contract is with the supplier.", "Fault", "high", "joao", "prn1", 2, "replacement", ago(20), ago(18), false, "Supplier confirmed the fuser unit is beyond repair."),
  t(3, "Reinstall Windows and office software", "PC is very slow and shows disk errors at boot.", "Maintenance", "normal", "marta", "pc1", 1, "awaiting_part", ago(6), null, true),
  t(4, "Cannot access shared folder", "Shared folder `\\\\files\\urbanismo` returns *Access denied*.", "Access", "high", "joao", "pc2", 1, "pending", ago(2)),
  t(5, "New e-mail account", "New staff member in HR needs an institutional e-mail account.", "E-mail", "low", "pedro", null, null, "", ago(1)),
  t(6, "Monitor flickering", "Reception monitor flickers after ~10 minutes.", "Fault", "normal", "lina", "mon1", null, "", ago(0, 5)),
  t(7, "VPN drops at night", "Remote connection drops every night around 22:00.", "Network / Internet", "critical", "marta", null, 2, "partial", ago(3), null, true),
];

const log = (n, author, text, at, minutes = null, statusChange = false) =>
  initialTickets[n - 1].log.unshift({ id: crypto.randomUUID(), author, text, at, minutes, statusChange });

log(1, 1, "Connected the laptop to the projector and tested Teams audio and camera.", ago(27, 2), 20);
log(1, 1, "Status → **Solved**", ago(27, 1), null, true);
log(2, 2, "Cleaned the paper path and replaced the pickup roller. Still jams.", ago(19), 45);
log(2, 2, "Status → **Replacement necessary**", ago(18), null, true);
log(3, 1, "Backed up the user's documents to the file server.", ago(6), 30);
log(3, 1, "SMART test: **reallocated sectors 412**. The disk is failing.", ago(5, 20), 15);
log(3, 1, "Status → **Awaiting part / material**", ago(5, 19), null, true);
log(3, 1, "Ordered a 512 GB SSD. Supplier says delivery on Monday.", ago(5, 18));
log(4, 1, "Checked group membership: user is not in `GG_Urbanismo`.", ago(1, 20), 10);

export const code = (n) => `T-${String(n).padStart(4, "0")}`;
export const techName = (id) => technicians.find((x) => x.id === id)?.name;
export const initials = (name) => name.split(" ").slice(0, 2).map((p) => p[0]).join("").toUpperCase();
