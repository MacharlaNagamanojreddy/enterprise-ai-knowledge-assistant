import { describe, expect, it } from "vitest";
import { AxiosError, AxiosHeaders } from "axios";
import { getErrorMessage } from "@/api/client";
import { formatBytes, initials, pageLabel } from "@/lib/format";
import { passwordProblem } from "@/pages/RegisterPage";

function axiosError(status: number | null, data?: unknown) {
  const config = { headers: new AxiosHeaders() };
  const response = status === null ? undefined
    : { status, data, statusText: "", headers: {}, config } as never;
  return new AxiosError("fail", "ERR", config, undefined, response);
}

describe("getErrorMessage", () => {
  it("uses FastAPI string details", () => {
    expect(getErrorMessage(axiosError(409, { detail: "Already exists" }))).toBe("Already exists");
  });
  it("formats 422 validation errors with the field name", () => {
    const err = axiosError(422, { detail: [{ loc: ["body", "name"], msg: "Value error, Name cannot be blank" }] });
    expect(getErrorMessage(err)).toBe("name: Name cannot be blank");
  });
  it("explains network failures", () => {
    expect(getErrorMessage(axiosError(null))).toMatch(/Cannot reach the server/);
  });
});

describe("passwordProblem mirrors the API's rules", () => {
  it.each([
    ["", undefined],
    ["short1", "At least 8 characters"],
    ["onlyletters", "Include at least one letter and one number"],
    ["12345678", "Include at least one letter and one number"],
    ["a1".repeat(40), "At most 72 bytes"],
    ["Password123", undefined],
  ])("%s", (pw, expected) => expect(passwordProblem(pw)).toBe(expected));
});

describe("format helpers", () => {
  it("formats sizes, pages and initials", () => {
    expect(formatBytes(512)).toBe("512 B");
    expect(formatBytes(2048)).toBe("2.0 KB");
    expect(formatBytes(3 * 1024 * 1024)).toBe("3.0 MB");
    expect(pageLabel(3, 3)).toBe("p. 3");
    expect(pageLabel(3, 5)).toBe("pp. 3–5");
    expect(pageLabel(null, null)).toBeNull();
    expect(initials("Jane Q Cooper")).toBe("JQ");
  });
});
