/** Primary submit button that shows a spinner and blocks double-submits. */
export default function SubmitButton({ loading, loadingText = 'Please wait…', children, className = '', ...props }) {
  return (
    <button type="submit" className={`btn btn-primary ${className}`} disabled={loading} aria-busy={loading} {...props}>
      {loading ? (
        <>
          <span className="spinner-border spinner-border-sm me-2" aria-hidden="true" />
          {loadingText}
        </>
      ) : children}
    </button>
  )
}
