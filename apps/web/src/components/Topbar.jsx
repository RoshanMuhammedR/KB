export default function Topbar({ title, action }) {
  return (
    <div className="topbar">
      <div>
        <div className="tiny mono">Workspace</div>
        <strong>{title}</strong>
      </div>
      {action}
    </div>
  );
}

