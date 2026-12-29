// Code-Stil für JavaScript und TypeScript nach dem Airbnb JavaScript Style Guide, siehe THIRD-PARTY.md.
// Gilt in Projekten ohne eigenen Linter, scripts/style.py meldet nur geänderte Zeilen.
//
// `eslint-disable` wirkt hier nicht. Deshalb fehlen Airbnb-Regeln, die auch richtigen Code treffen:
// no-await-in-loop, no-promise-executor-return, no-void, consistent-return, class-methods-use-this, dot-notation,
// no-bitwise, no-control-regex, no-undef, no-use-before-define, `props` in no-param-reassign, das Verbot von for...of.
// Ebenso fehlen reine Geschmacksfragen wie no-plusplus, no-continue und prefer-destructuring.
import a11y from "eslint-plugin-jsx-a11y";
import hooks from "eslint-plugin-react-hooks";
import ts from "typescript-eslint";

const code = "**/*.{js,mjs,cjs,jsx,ts,mts,cts,tsx}";
const on = (...names) => Object.fromEntries(names.map((name) => [name, "error"]));

export default [
  {
    files: [code],
    linterOptions: { noInlineConfig: true, reportUnusedDisableDirectives: "off" },
    languageOptions: { parserOptions: { ecmaFeatures: { jsx: true } } },
    rules: {
      ...on(
        // Fehler
        "default-case-last", "default-param-last", "for-direction", "getter-return", "guard-for-in",
        "no-async-promise-executor", "no-caller", "no-case-declarations", "no-class-assign", "no-compare-neg-zero",
        "no-cond-assign", "no-const-assign", "no-constructor-return", "no-debugger", "no-delete-var", "no-dupe-args",
        "no-dupe-class-members", "no-dupe-else-if", "no-dupe-keys", "no-duplicate-case", "no-empty",
        "no-empty-character-class", "no-empty-pattern", "no-eval", "no-ex-assign", "no-extend-native", "no-fallthrough",
        "no-func-assign", "no-global-assign", "no-implied-eval", "no-import-assign", "no-invalid-regexp",
        "no-irregular-whitespace", "no-loss-of-precision", "no-misleading-character-class", "no-new-func",
        "no-new-wrappers", "no-obj-calls", "no-octal", "no-octal-escape", "no-param-reassign", "no-proto",
        "no-prototype-builtins", "no-script-url", "no-self-assign", "no-self-compare", "no-sequences", "no-setter-return",
        "no-shadow-restricted-names", "no-sparse-arrays", "no-template-curly-in-string", "no-this-before-super",
        "no-throw-literal", "no-unreachable", "no-unreachable-loop", "no-unsafe-finally", "no-unsafe-negation",
        "no-unsafe-optional-chaining", "no-useless-backreference", "no-with", "prefer-promise-reject-errors",
        "require-yield", "symbol-description", "use-isnan", "valid-typeof",
        // Lesbarkeit
        "no-else-return", "no-extra-bind", "no-extra-boolean-cast", "no-labels", "no-lone-blocks", "no-lonely-if",
        "no-multi-assign", "no-multi-str", "no-nested-ternary", "no-new", "no-regex-spaces", "no-return-assign",
        "no-undef-init", "no-unneeded-ternary", "no-unused-labels", "no-useless-catch", "no-useless-computed-key",
        "no-useless-concat", "no-useless-escape", "no-useless-rename", "no-useless-return", "no-var",
        "object-shorthand", "operator-assignment", "prefer-arrow-callback", "prefer-exponentiation-operator",
        "prefer-numeric-literals", "prefer-object-spread", "prefer-regex-literals", "prefer-rest-params",
        "prefer-spread", "prefer-template", "yoda",
      ),
      "array-callback-return": ["error", { allowImplicit: true }],
      camelcase: ["error", { properties: "never", ignoreDestructuring: true, ignoreImports: true,
        allow: ["^unstable_", "^experimental_"] }],
      curly: ["error", "multi-line"],
      eqeqeq: ["error", "always", { null: "ignore" }],
      "new-cap": ["error", { capIsNew: false }],
      "no-duplicate-imports": ["error", { allowSeparateTypeImports: true }],
      "no-restricted-globals": ["error", { name: "isNaN", message: "Nimm Number.isNaN." },
        { name: "isFinite", message: "Nimm Number.isFinite." }],
      "one-var": ["error", "never"],
      "prefer-const": ["error", { destructuring: "all" }],
    },
  },
  // Der Style Guide kennt kein TypeScript. Schaltet auch ab, was der Compiler selbst prüft.
  ...ts.configs.recommended.map((config) => ({ files: [code], ...config })),
  {
    files: [code],
    rules: {
      ...on("@typescript-eslint/no-loop-func", "@typescript-eslint/no-shadow", "@typescript-eslint/no-useless-constructor"),
      "@typescript-eslint/no-explicit-any": ["error", { ignoreRestArgs: true }],
      "@typescript-eslint/no-unused-vars": ["error", { args: "after-used", ignoreRestSiblings: true, argsIgnorePattern: "^_",
        varsIgnorePattern: "^(_|T($|[A-Z][a-z]))", // TData: Wer ein fremdes Interface erweitert, muss alle Parameter nennen
        destructuredArrayIgnorePattern: "^_", caughtErrors: "none" }],
    },
  },
  {
    files: ["**/*.{js,cjs,cts}"],
    rules: { "@typescript-eslint/no-require-imports": "off" },
  },
  {
    files: ["**/*.{jsx,tsx}", "**/use[A-Z]*.{js,ts}"],
    plugins: { "jsx-a11y": a11y, "react-hooks": hooks },
    rules: { ...a11y.configs.recommended.rules, ...on("react-hooks/rules-of-hooks", "react-hooks/exhaustive-deps") },
  },
  {
    files: ["**/*.{test,spec}.*", "**/{test,tests,__tests__,e2e}/**"],
    rules: { "@typescript-eslint/no-unused-expressions": "off" }, // expect(x).to.be.true
  },
];
