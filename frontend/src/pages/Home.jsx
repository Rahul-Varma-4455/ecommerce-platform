import { Link } from 'react-router-dom'

function Home() {
  return (
    <div>
      <section className="hero-section">

        <div className="hero-content">

          <p className="hero-small-text">
            WELCOME TO SHOPSPHERE
          </p>

          <h1>
            Everything you need,
            <br />
            in one place.
          </h1>

          <p className="hero-description">
            Discover products from trusted sellers,
            manage your orders, and enjoy a simple
            shopping experience.
          </p>

          <Link to="/products" className="primary-button home-explore-button">
            Explore Products
          </Link>

        </div>

        <div className="hero-visual" aria-hidden="true">
          <div className="hero-orbit hero-orbit-one" />
          <div className="hero-orbit hero-orbit-two" />
          <div className="hero-product hero-product-main">
            <span className="hero-product-spark">✦</span>
            <span className="hero-product-emoji">🪴</span>
            <span className="hero-product-caption">Everyday essentials</span>
          </div>
          <div className="hero-float-card hero-float-top">
            <span className="hero-float-icon">✳</span>
            <span><strong>Thoughtfully picked</strong><small>Made to make your day</small></span>
          </div>
          <div className="hero-float-card hero-float-bottom">
            <span className="hero-rating">★★★★★</span>
            <span><strong>Little things, loved</strong><small>Find your next favorite</small></span>
          </div>
        </div>

      </section>

      <section className="features">

        <div className="feature-card">
          <div className="feature-icon">🛍️</div>

          <h2>Wide Selection</h2>

          <p>
            Browse products from multiple categories
            and sellers.
          </p>
        </div>

        <div className="feature-card">
          <div className="feature-icon">🚚</div>

          <h2>Easy Orders</h2>

          <p>
            Track your orders from placement to delivery.
          </p>
        </div>

        <div className="feature-card">
          <div className="feature-icon">🔐</div>

          <h2>Secure</h2>

          <p>
            Role-based authentication keeps your
            account protected.
          </p>
        </div>

      </section>
    </div>
  )
}

export default Home
