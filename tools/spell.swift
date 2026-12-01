import AppKit
let sc = NSSpellChecker.shared
_ = sc.setLanguage("en_US")
while let line = readLine() {
  let w = line.trimmingCharacters(in: .whitespaces)
  if w.isEmpty { continue }
  let r = sc.checkSpelling(of: w, startingAt: 0, language: "en_US", wrap: false, inSpellDocumentWithTag: 0, wordCount: nil)
  if r.location == NSNotFound { print(w) }
}
