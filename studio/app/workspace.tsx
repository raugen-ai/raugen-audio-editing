"use client";

import { useEffect, useRef, useState, type ButtonHTMLAttributes, type ReactNode } from "react";
import { ThemeToggle } from "./theme";

export { Icon } from "./icons";
export type { IconName } from "./icons";
import { Icon, type IconName } from "./icons";

export function ToolButton({
  icon,
  children,
  title,
  ...props
}: ButtonHTMLAttributes<HTMLButtonElement> & { icon?: IconName }) {
  return (
    <button
      type="button"
      title={title || props["aria-label"] || (typeof children === "string" ? children : undefined)}
      {...props}
    >
      {icon && <Icon name={icon} />} {children}
    </button>
  );
}

export function Header({
  product,
  badge,
  documentName,
  children,
}: {
  product: string;
  badge: string;
  documentName: string;
  children?: ReactNode;
}) {
  return (
    <header className="header">
      <div className="brand">
        <span className="mark">{badge}</span>
        <span>
          raugen <strong>{product}</strong>
        </span>
      </div>
      <div className="document-name">
        <Icon name="file" size={14} />
        <span>{documentName}</span>
      </div>
      <div className="header-end">
        <span className="local">
          <i />
          Local workspace
        </span>
        <ThemeToggle />
        {children}
      </div>
    </header>
  );
}

export function RibbonTabs({
  tabs,
  value,
  onChange,
  children,
}: {
  tabs: { id: string; label: string }[];
  value: string;
  onChange: (id: string) => void;
  children?: ReactNode;
}) {
  const ref = useRef<HTMLElement>(null);
  return (
    <nav className="ribbon-tabs" aria-label="Workspace tools" ref={ref}>
      <div role="tablist" aria-label="Tool categories">
        {tabs.map((tab, index) => (
          <button
            key={tab.id}
            role="tab"
            aria-selected={value === tab.id}
            tabIndex={value === tab.id ? 0 : -1}
            className={value === tab.id ? "active" : ""}
            onClick={() => onChange(tab.id)}
            onKeyDown={(event) => {
              let next: number | undefined;
              if (event.key === "ArrowRight") next = (index + 1) % tabs.length;
              if (event.key === "ArrowLeft") next = (index + tabs.length - 1) % tabs.length;
              if (event.key === "Home") next = 0;
              if (event.key === "End") next = tabs.length - 1;
              if (next !== undefined) {
                event.preventDefault();
                onChange(tabs[next].id);
                ref.current?.querySelectorAll<HTMLButtonElement>('[role="tab"]')[next]?.focus();
              }
            }}
          >
            {tab.label}
          </button>
        ))}
      </div>
      <div className="ribbon-end">{children}</div>
    </nav>
  );
}

export function ToolGroup({ label, children }: { label: string; children: ReactNode }) {
  return (
    <div className="tool-group" role="group" aria-label={label}>
      <div className="group-actions">{children}</div>
      <span className="group-label">{label}</span>
    </div>
  );
}

export function PanelHeading({ children, count }: { children: ReactNode; count?: number }) {
  return (
    <div className="panel-heading">
      <span>{children}</span>
      {count !== undefined && <span className="count">{count}</span>}
    </div>
  );
}

export function DocumentTab({
  name,
  detail,
  icon = "file",
}: {
  name: string;
  detail?: string;
  icon?: IconName;
}) {
  return (
    <div className="document-bar">
      <div className="document-tab">
        <Icon name={icon} size={14} />
        <span>{name}</span>
      </div>
      <span className="document-detail">{detail}</span>
    </div>
  );
}

export function EmptyState({
  icon,
  title,
  description,
  formats,
  onOpen,
}: {
  icon: IconName;
  title: string;
  description: string;
  formats: string;
  onOpen: () => void;
}) {
  return (
    <div className="empty-state">
      <div className="empty-art">
        <div className="empty-sheet back" />
        <div className="empty-sheet">
          <Icon name={icon} size={38} />
        </div>
      </div>
      <h1>{title}</h1>
      <p>{description}</p>
      <ToolButton icon="open" className="primary" onClick={onOpen}>
        Open from computer
      </ToolButton>
      <span className="empty-formats">{formats}</span>
    </div>
  );
}

export function ErrorNotice({ message, onDismiss }: { message: string; onDismiss: () => void }) {
  if (!message) return null;
  return (
    <div className="error-notice" role="alert">
      <span>{message}</span>
      <button aria-label="Dismiss error" onClick={onDismiss}>
        <Icon name="close" size={14} />
      </button>
    </div>
  );
}

export function ExportMenu({
  items,
  onExport,
  disabled,
}: {
  items: { id: string; label: string; detail: string }[];
  onExport: (id: string) => void;
  disabled?: boolean;
}) {
  const ref = useRef<HTMLDetailsElement>(null);
  useEffect(() => {
    const close = (event: PointerEvent) => {
      if (!ref.current?.contains(event.target as Node)) ref.current?.removeAttribute("open");
    };
    const key = (event: KeyboardEvent) => {
      if (event.key === "Escape" && ref.current?.open) {
        ref.current?.removeAttribute("open");
        ref.current?.querySelector("summary")?.focus();
      }
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", key);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", key);
    };
  }, []);
  return (
    <details className="export-menu" ref={ref}>
      <summary
        className={`primary ${disabled ? "disabled" : ""}`}
        aria-disabled={disabled}
        onClick={(event) => {
          if (disabled) event.preventDefault();
        }}
      >
        <Icon name="export" size={15} />
        Export
        <Icon name="down" size={12} />
      </summary>
      <div className="export-dropdown">
        {items.map((item) => (
          <button
            key={item.id}
            disabled={disabled}
            onClick={() => {
              onExport(item.id);
              ref.current?.removeAttribute("open");
            }}
          >
            <span className="format-badge">{item.id.toUpperCase()}</span>
            <span>
              <strong>{item.label}</strong>
              <small>{item.detail}</small>
            </span>
          </button>
        ))}
      </div>
    </details>
  );
}

export type MenuCommand = {
  label: string;
  icon?: IconName;
  shortcut?: string;
  disabled?: boolean;
  onSelect: () => void;
};
export function MenuBar({
  file,
  edit,
  product,
}: {
  file: MenuCommand[];
  edit: MenuCommand[];
  product: string;
}) {
  const ref = useRef<HTMLElement>(null);
  const [hidden, setHidden] = useState(false);
  const [about, setAbout] = useState(false);
  const aboutRef = useRef<HTMLDialogElement>(null);
  useEffect(() => {
    const close = (event: PointerEvent) => {
      if (!ref.current?.contains(event.target as Node))
        ref.current?.querySelectorAll("details[open]").forEach((item) => item.removeAttribute("open"));
    };
    const escape = (event: KeyboardEvent) => {
      if (event.key === "Escape")
        ref.current?.querySelectorAll("details[open]").forEach((item) => {
          item.removeAttribute("open");
          item.querySelector("summary")?.focus();
        });
    };
    document.addEventListener("pointerdown", close);
    document.addEventListener("keydown", escape);
    return () => {
      document.removeEventListener("pointerdown", close);
      document.removeEventListener("keydown", escape);
    };
  }, []);
  useEffect(() => {
    if (about) aboutRef.current?.showModal();
    else aboutRef.current?.close();
  }, [about]);
  const menus = [
    { label: "File", items: file },
    { label: "Edit", items: edit },
    {
      label: "View",
      items: [
        {
          label: hidden ? "Show side panels" : "Hide side panels",
          icon: "layers" as IconName,
          onSelect: () => {
            ref.current?.closest(".app")?.toggleAttribute("data-focus", !hidden);
            setHidden(!hidden);
          },
        },
        {
          label: "Full screen",
          icon: "fit" as IconName,
          onSelect: () => {
            const action = document.fullscreenElement
              ? document.exitFullscreen()
              : document.documentElement.requestFullscreen();
            action.catch(() => {});
          },
        },
      ],
    },
    {
      label: "Help",
      items: [{ label: `About raugen ${product}`, icon: "file" as IconName, onSelect: () => setAbout(true) }],
    },
  ];
  return (
    <>
      <nav
        className="menubar"
        onBlur={(event) => {
          if (event.relatedTarget && !event.currentTarget.contains(event.relatedTarget as Node))
            event.currentTarget
              .querySelectorAll("details[open]")
              .forEach((item) => item.removeAttribute("open"));
        }}
        aria-label="Application menu"
        ref={ref}
      >
        {menus.map((menu) => (
          <details key={menu.label} name="application-menu">
            <summary>{menu.label}</summary>
            <div className="menu-dropdown" role="group" aria-label={menu.label}>
              {menu.items.map((item: MenuCommand) => (
                <button
                  key={item.label}
                  disabled={item.disabled}
                  onClick={(event) => {
                    event.currentTarget.closest("details")?.removeAttribute("open");
                    item.onSelect();
                  }}
                >
                  <span className="menu-command-icon">
                    {item.icon && <Icon name={item.icon} size={14} />}
                  </span>
                  <span>{item.label}</span>
                  {item.shortcut && <kbd>{item.shortcut}</kbd>}
                </button>
              ))}
            </div>
          </details>
        ))}
      </nav>
      <dialog
        className="about-dialog"
        ref={aboutRef}
        onCancel={() => setAbout(false)}
        onClick={(event) => {
          if (event.target === event.currentTarget) setAbout(false);
        }}
      >
        <div className="about-heading">
          <span className="mark">R</span>
          <strong>raugen {product}</strong>
          <button aria-label="Close about dialog" onClick={() => setAbout(false)}>
            <Icon name="close" size={16} />
          </button>
        </div>
        <p>Use View to hide the side panels or enter full screen.</p>
        <div className="about-local">
          <Icon name="shield" size={18} />
          <div>
            <strong>Local by design</strong>
            <p>
              Files are processed on this device. Save a project to keep editing or export the mix to share
              it.
            </p>
          </div>
        </div>
        <button className="primary" onClick={() => setAbout(false)}>
          Back to workspace
        </button>
      </dialog>
    </>
  );
}
