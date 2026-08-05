export default function PeopleGrid({ people, onSelectPerson }) {
  if (!people.length) {
    return <p className="px-5 py-10 text-center text-sm text-muted">Fețele detectate vor apărea aici.</p>
  }

  return (
    <div className="grid grid-cols-3 gap-x-3.5 gap-y-5 px-5 py-6 sm:grid-cols-5 sm:px-8 md:grid-cols-6">
      {people.map((person) => (
        <button
          key={person.id}
          type="button"
          onClick={() => onSelectPerson(person)}
          className="aspect-square rounded-full bg-cover bg-center transition-transform hover:scale-[1.03]"
          style={{ backgroundImage: `url(${person.cover_image_url})`, backgroundColor: 'var(--color-border)' }}
          aria-label="Vezi pozele acestei persoane"
        />
      ))}
    </div>
  )
}
