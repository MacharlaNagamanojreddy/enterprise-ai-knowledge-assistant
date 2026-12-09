import { useState } from "react";
import { describe, expect, it, vi } from "vitest";
import { render, screen } from "@testing-library/react";
import userEvent from "@testing-library/user-event";
import { MemoryRouter } from "react-router-dom";
import { Modal } from "@/components/ui/Modal";
import { ButtonLink } from "@/components/ui/Button";
import { Input } from "@/components/ui/Field";
import { plural } from "@/lib/format";

function DialogHarness() {
  const [open, setOpen] = useState(false);
  return (
    <>
      <button onClick={() => setOpen(true)}>Open dialog</button>
      <a href="#behind">Behind the dialog</a>
      <Modal open={open} onClose={() => setOpen(false)} title="New knowledge base"
        footer={<><button>Cancel</button><button>Create</button></>}>
        <input aria-label="Name" />
      </Modal>
    </>
  );
}

describe("dialog accessibility (B05)", () => {
  it("keeps focus inside, closes on Escape, and returns focus to the opener", async () => {
    const user = userEvent.setup();
    render(<DialogHarness />);
    const opener = screen.getByRole("button", { name: "Open dialog" });
    await user.click(opener);
    expect(screen.getByRole("textbox", { name: "Name" })).toHaveFocus();

    for (let i = 0; i < 7; i++) await user.tab();
    const dialog = screen.getByRole("dialog");
    expect(dialog.contains(document.activeElement)).toBe(true);
    expect(screen.getByText("Behind the dialog")).not.toHaveFocus();

    await user.keyboard("{Escape}");
    expect(screen.queryByRole("dialog")).not.toBeInTheDocument();
    expect(opener).toHaveFocus();
  });
});

describe("ButtonLink (B18)", () => {
  it("is a single link, with no button nested inside", () => {
    render(<MemoryRouter><ButtonLink to="/chat">New chat</ButtonLink></MemoryRouter>);
    const link = screen.getByRole("link", { name: "New chat" });
    expect(link).toHaveAttribute("href", "/chat");
    expect(link.querySelector("button")).toBeNull();
  });
});

describe("password field", () => {
  it("can reveal and hide the password", async () => {
    const user = userEvent.setup();
    render(<Input label="Password" type="password" defaultValue="secret1" />);
    const field = screen.getByLabelText("Password");
    expect(field).toHaveAttribute("type", "password");
    await user.click(screen.getByRole("button", { name: "Show password" }));
    expect(field).toHaveAttribute("type", "text");
    await user.click(screen.getByRole("button", { name: "Hide password" }));
    expect(field).toHaveAttribute("type", "password");
  });
});

describe("plural (B15)", () => {
  it("uses the singular for one", () => {
    expect(plural(1, "file")).toBe("1 file");
    expect(plural(0, "file")).toBe("0 files");
    expect(plural(3, "document")).toBe("3 documents");
    vi.restoreAllMocks();
  });
});
